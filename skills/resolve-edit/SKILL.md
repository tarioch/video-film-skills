---
name: resolve-edit
description: Do the edit of a planned film in DaVinci Resolve (Free or Studio) - import the FCPXML timeline, keep a backup timeline, place the music bed, set clip volumes, zoom keyframes, colour grades, rendered titles and cross-fades from an edit sheet with timecodes, and apply review changes (ripple delete, insert, re-trim) safely. Uses Python (via uv) for the edit sheet and title overlays, ffmpeg, and a Resolve MCP bridge or computer use for Resolve itself. Works on a film-plan project folder.
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/run *)
---

# Edit in DaVinci Resolve

The planning skills decide everything with numbers (`references/project-folder.md`); this skill turns them into a
Resolve timeline and keeps it consistent through review rounds. `edit_sheet.py` lists every value with its
timecode; Resolve gets them through a Resolve MCP bridge where it has a working tool, and through the user
interface (computer use) where it does not.

Run the scripts through the launcher, with the Bash tool: `${CLAUDE_SKILL_DIR}/scripts/run <script.py> [args]`.
The skill allows exactly that command, so it runs in auto mode; calling a script another way gets refused there.
If a launcher command is refused after a new message from the user, invoke this skill again. Give every path as
an absolute path.

## Rules

- Keep the imported timeline untouched as a backup and edit a duplicate. Before a review round, duplicate again.
- Never delete clips, ripple delete or start a render without the user's go-ahead for that change.
- After a bridge call times out or reports an unknown outcome, do not repeat it: look at the timeline first (a
  frame, the playhead position, the clip under it) to see whether it happened.
- Verify every change where it happened: playhead to the timecode, a frame of the result. Report only what you saw.
- `references/resolve-ui.md` has the Resolve recipes that worked and the ones that did not.

## Before you start, find out

- The project folder (`<project>`) with `timeline.json` and the `.fcpxml` (`film-plan`), and which of
  `audio.json`, `music/music_bed.wav` (`film-sound`), `zooms.json`, `grades.json` (`film-color`) exist.
- How Resolve is reached: a Resolve MCP bridge (check its status tool), computer use, or the user clicking.
- The Resolve project: its timeline format must match `project.json` (size, frame rate) before importing.

## Steps

### 1. Sheet and titles

```bash
${CLAUDE_SKILL_DIR}/scripts/run edit_sheet.py --project <project>
${CLAUDE_SKILL_DIR}/scripts/run titles.py --project <project>
```

`edit_sheet.md` is the checklist for the steps below; titles are rendered to `titles/`. Show the user
`analysis/titles_preview.jpg` before placing them.

### 2. Import

File > Import > Timeline, pick the `.fcpxml`, with the media found (relink if asked). Check the timeline: start
timecode, end timecode and clip count as `fcpxml.py` reported; markers for chapters and zooms. Duplicate the
timeline (Media Pool, right-click > Duplicate Timeline) and work in the copy.

### 3. Sound

Place `music/music_bed.wav` at the timeline start on an audio track of its own (`edit_sheet.md`, "Tracks"), at
0 dB. Set each clip's volume from the sheet (Inspector > Audio > Volume); "mute" clips get their audio disabled.
Lock the music track before any ripple edit (`references/resolve-ui.md`).

### 4. Zooms, grades, titles, fades

- Zooms: Inspector > Transform, Zoom and Position X/Y as in the sheet; for a push, a keyframe at each listed frame.
  A bridge's zoom tool can do it in one call where it works; check the result on a frame either way.
- Grades: Color page, or a bridge's CDL tool, with the values from the sheet.
- Titles: the `.mov` files on a video track above the clips at the listed timecodes.
- Cross-fades come from the FCPXML. Check that each is centred on its cut at the listed length.

### 5. Review with the user

Let the user watch the timeline (or a quick render). Collect their changes as a list, then apply them one at a
time: changes to cuts go into `cutlist.md` first (`film-plan`), then `fcpxml.py`, `edit_sheet.py` and, when cuts
moved, `musicbed.py` (`film-sound`) again; the new sheet gives the timecodes for the change in Resolve. After each
change, check the following clips' timecodes against the new sheet: a ripple edit that went wrong shows there.
Save the project, then hand over to `film-deliver`.
