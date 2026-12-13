from datetime import datetime
from io import BytesIO
import unittest
from esafe_project_manager import operations_rules as r


def resource(**changes):
    return {"enabled": 1, "timezone": "Asia/Colombo", "daily_hours": 8,
            "working_days": "0,1,2,3,4", "work_start": "09:00", "work_end": "17:00",
            "exceptions": [], **changes}


class OperationsRules(unittest.TestCase):
    def test_capacity_holidays_weekends_and_disabled(self):
        self.assertEqual(r.capacity(resource(), "2026-12-11"), 8)
        self.assertEqual(r.capacity(resource(), "2026-12-12"), 0)
        self.assertEqual(r.capacity(resource(exceptions=[{"day": "2026-12-12", "hours": 4}]), "2026-12-12"), 4)
        self.assertEqual(r.capacity(resource(enabled=0), "2026-12-11"), 0)

    def test_invalid_capacity_and_calendars(self):
        for value in (float("nan"), float("inf"), -1, 25):
            with self.assertRaises(ValueError):
                r.hours(value)
        for data in (resource(timezone="wrong"), resource(working_days="0,0"), resource(daily_hours=9), resource(work_end="08:00"), resource(exceptions=[{"day": "2026-12-11", "hours": 9}])):
            with self.assertRaises(ValueError):
                r.calendar(data)

    def test_timezone_and_adjacent_bookings(self):
        a, b = r.booking(resource(), "2026-12-11T09:00", "2026-12-11T10:00")
        self.assertEqual(a, datetime(2026, 12, 11, 3, 30))
        self.assertFalse(r.overlaps(a, b, b, datetime(2026, 12, 11, 5)))
        self.assertTrue(r.overlaps(a, b, a, b))

    def test_dst_gap_and_fold_rejected(self):
        for local in ("2026-03-08T02:30", "2026-11-01T01:30"):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                r.utc_from_local(local, "America/New_York")
        self.assertEqual(r.utc_from_local("2026-03-08T03:30", "America/New_York"), datetime(2026, 3, 8, 7, 30))

    def test_booking_must_fit_work_day(self):
        for start, end in (("2026-12-11T08:00", "2026-12-11T10:00"), ("2026-12-12T09:00", "2026-12-12T10:00"), ("2026-12-11T16:00", "2026-12-12T10:00")):
            with self.assertRaises(ValueError):
                r.booking(resource(), start, end)

    def test_load_does_not_double_count_task_bookings(self):
        allocations = [{"task": "T", "hours": 4, "status": "Planned"}, {"task": "X", "hours": 8, "status": "Cancelled"}]
        appointment = {"task": "T", "start_utc": "2026-12-11 09:00", "end_utc": "2026-12-11 11:00", "status": "Completed"}
        self.assertEqual(r.load_hours(allocations, [appointment]), 4)
        self.assertEqual(r.load_hours(allocations, [{**appointment, "task": None}]), 6)
        self.assertEqual(r.load_hours(allocations, [{**appointment, "end_utc": "2026-12-11 15:00"}]), 6)

    def test_checklist_completion_required_fail_and_evidence(self):
        item = {"item_key": "a", "label": "Inspect", "required": 1, "photo_required": 1, "result": "Pending"}
        with self.assertRaisesRegex(ValueError, "required"):
            r.checklist_items([item], True)
        with self.assertRaisesRegex(ValueError, "notes"):
            r.checklist_items([{**item, "result": "Fail"}], True, ["a"])
        with self.assertRaisesRegex(ValueError, "photo"):
            r.checklist_items([{**item, "result": "Pass"}], True)
        r.checklist_items([{**item, "result": "Fail", "notes": "Needs correction"}], True, ["a"])
        r.checklist_items([{**item, "result": "N/A"}], True)

    def test_evidence_identity_cannot_disappear(self):
        item = {"item_key": "a", "label": "Inspect"}
        with self.assertRaises(ValueError):
            r.checklist_items([item], evidence_keys=["other"])
        with self.assertRaises(ValueError):
            r.checklist_items([item, item])

    def test_photo_reencoded_and_metadata_removed(self):
        from PIL import Image
        source = BytesIO()
        im = Image.new("RGB", (2400, 1200), "green")
        exif = Image.Exif(); exif[270] = "Private GPS context"
        im.save(source, format="JPEG", exif=exif)
        result = Image.open(BytesIO(r.clean_photo(source.getvalue())))
        self.assertEqual(result.size, (2000, 1000))
        self.assertFalse(result.getexif())

    def test_non_photos_and_oversized_uploads_rejected(self):
        for content in (b"<svg></svg>", b"", b"x" * (8 * 1024 * 1024 + 1)):
            with self.assertRaises(ValueError):
                r.clean_photo(content)
