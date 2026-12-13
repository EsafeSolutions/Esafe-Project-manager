"""Calendar, booking and inspection rules shared by all server write paths."""
from datetime import date, datetime, time, timezone
from io import BytesIO
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def hours(value, maximum=24):
    try:
        number = float(value)
    except (ValueError, TypeError):
        raise ValueError("Enter valid hours.") from None
    if not math.isfinite(number) or not 0 <= number <= maximum:
        raise ValueError(f"Hours must be between 0 and {maximum}.")
    return number


def calendar(resource):
    try:
        ZoneInfo(resource.get("timezone") or "")
        days = [int(x) for x in (resource.get("working_days") or "").split(",")]
        start = time.fromisoformat(str(resource.get("work_start") or "09:00"))
        end = time.fromisoformat(str(resource.get("work_end") or "17:00"))
    except (ValueError, ZoneInfoNotFoundError):
        raise ValueError("Use a valid IANA timezone, working weekdays (0–6) and work times.") from None
    if not days or len(set(days)) != len(days) or any(x < 0 or x > 6 for x in days):
        raise ValueError("Working days must be unique numbers from 0 (Monday) to 6 (Sunday).")
    if end <= start:
        raise ValueError("The working window must end after it starts, on the same day.")
    window = (end.hour * 60 + end.minute - start.hour * 60 - start.minute) / 60
    if hours(resource.get("daily_hours")) > window:
        raise ValueError("Daily capacity cannot exceed the working window.")
    seen = set()
    for row in resource.get("exceptions") or []:
        day = str(row.get("day"))
        date.fromisoformat(day)
        if day in seen:
            raise ValueError("Use only one availability override per date.")
        seen.add(day)
        if hours(row.get("hours")) > window:
            raise ValueError("An override cannot exceed the working window.")
    return days, start, end


def capacity(resource, day):
    day = str(day)
    weekday = date.fromisoformat(day).weekday()
    if not resource.get("enabled"):
        return 0.0
    for row in resource.get("exceptions") or []:
        if str(row.get("day")) == day:
            return hours(row.get("hours"))
    return hours(resource.get("daily_hours")) if weekday in calendar(resource)[0] else 0.0


def utc_from_local(value, zone):
    """Reject DST gaps and folds rather than silently booking the wrong hour."""
    local = datetime.fromisoformat(str(value))
    if local.tzinfo is not None or local.second or local.microsecond:
        raise ValueError("Enter local date and time to the minute without an offset.")
    tz = ZoneInfo(zone)
    possible = set()
    for fold in (0, 1):
        utc = local.replace(tzinfo=tz, fold=fold).astimezone(timezone.utc)
        if utc.astimezone(tz).replace(tzinfo=None) == local:
            possible.add(utc)
    if len(possible) != 1:
        raise ValueError("This local time is ambiguous or does not exist due to a clock change. Choose another time.")
    return possible.pop().replace(tzinfo=None)


def booking(resource, start, end):
    _, work_start, work_end = calendar(resource)
    a, b = datetime.fromisoformat(str(start)), datetime.fromisoformat(str(end))
    if a.date() != b.date() or b <= a:
        raise ValueError("An appointment must start and end on the same day, with a later end time.")
    if a.time() < work_start or b.time() > work_end or capacity(resource, a.date()) <= 0:
        raise ValueError("Choose an available date inside this employee's working window.")
    return utc_from_local(start, resource["timezone"]), utc_from_local(end, resource["timezone"])


def overlaps(start, end, other_start, other_end):
    return start < other_end and end > other_start


def load_hours(allocations, appointments):
    """For each task, count max(planned hours, booked hours); unlinked bookings add."""
    planned, booked = {}, {}
    for row in allocations:
        if row.get("status") != "Cancelled":
            key = row["task"]
            planned[key] = planned.get(key, 0) + hours(row["hours"])
    extra = 0.0
    for row in appointments:
        if row.get("status") == "Cancelled":
            continue
        duration = (datetime.fromisoformat(str(row["end_utc"])) - datetime.fromisoformat(str(row["start_utc"]))).total_seconds() / 3600
        if row.get("task"):
            booked[row["task"]] = booked.get(row["task"], 0) + duration
        else:
            extra += duration
    return extra + sum(max(planned.get(k, 0), booked.get(k, 0)) for k in planned.keys() | booked.keys())


def checklist_items(items, complete=False, evidence_keys=()):
    if not 1 <= len(items) <= 100:
        raise ValueError("A checklist needs between 1 and 100 items.")
    keys = set()
    for row in items:
        key = row.get("item_key")
        if not key or key in keys:
            raise ValueError("Checklist item identities must be unique.")
        keys.add(key)
        if not str(row.get("label") or "").strip() or len(row["label"]) > 200:
            raise ValueError("Each item needs a label of up to 200 characters.")
        result = row.get("result") or "Pending"
        if result not in {"Pending", "Pass", "Fail", "N/A"}:
            raise ValueError("Invalid checklist result.")
        if complete:
            if row.get("required") and result == "Pending":
                raise ValueError("Finish every required checklist item.")
            if result == "Fail" and not str(row.get("notes") or "").strip():
                raise ValueError("Describe each failed item in its notes.")
            if row.get("photo_required") and result != "N/A" and key not in evidence_keys:
                raise ValueError("Upload a photo for each item that requires evidence, or mark it N/A.")
    if not set(evidence_keys) <= keys:
        raise ValueError("Items with photo evidence cannot be removed.")


def clean_photo(content):
    """Decode actual raster content, bound pixels and strip EXIF/GPS by re-encoding."""
    if not content or len(content) > 8 * 1024 * 1024:
        raise ValueError("Choose a photo up to 8 MB.")
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        with Image.open(BytesIO(content)) as original:
            if original.format not in {"JPEG", "PNG", "WEBP"} or original.width * original.height > 20_000_000:
                raise ValueError("Use a JPEG, PNG or WebP photo up to 20 megapixels.")
            original.load()
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((2000, 2000))
            out = BytesIO()
            image.save(out, format="JPEG", quality=88)
            return out.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("This file is not a valid photo.") from None
