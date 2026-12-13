# ESAFE workspace design

The built-in Image Gen concept in `projects-concept.png` supplies the desktop Projects screen reference. Prompt: a complete, readable ESAFE Project Manager workspace with a pale cool sidebar, white content surface, violet accents, Projects/My Tasks/AI Planner navigation, a project table, and an AI planning entry. Generated with the built-in Image Gen tool; no generated raster is used as application UI.

## Tokens and components

- White content background; cool sidebar `#f4f5fa`; ink `#151720`; accent `#6750d8`; borders `#e4e6ee`.
- Inter with system fallback, deliberate heading and control sizes, 8px controls and restrained 10–12px panels.
- Sidebar, breadcrumb/search header, heading/actions, status tabs, open statistics, project table and AI banner.
- Reused buttons, native form controls, status labels, avatar initials, native dialogs, task drawer and list/board switch.
- Lucide outline icons, color paired with text, focus rings and reduced-motion support.

## Functional differences from the concept

- Statistics show the current user's accessible tasks rather than invented global totals.
- Sample dates and completion percentages derive from sample records and current dates instead of the concept's illustrative 2025 data.
- The search field filters actual projects; record counts and preview identity are genuine UI state.
- The mark uses an E for ESAFE. The primary screen retains the reference's table-based structure and palette.
- Production hides sample task counts rather than exposing fabricated or unfiltered counts. More features appear only when implemented.
- The AI entry opens a working planner. With no server configured, template output is labelled and OpenAI is disabled.

## Review checklist

Compare the reference and browser output for sidebar width, content alignment, heading/actions, typography hierarchy, white/violet palette, table spacing, status labels, progress bars and the AI banner. Check the native 1536×1024 reference size and a 390px mobile breakpoint. Native dialogs must trap focus and allow Escape when idle. Table overflow stays within its scrolling region rather than widening the page.
