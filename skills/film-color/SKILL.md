---
name: film-color
description: Even out the picture of a film edited from phone or camera clips - measure every cut (brightness, contrast range, colour cast), propose a correction per cut as ASC-CDL values (slope, offset, power, saturation) following a small set of rules, and show before/after frames for the user to approve. Uses ffmpeg and Python with numpy and Pillow (via uv). Works on a film-plan project folder; resolve-edit applies the values in DaVinci Resolve.
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/run *)
---

# Colour

Clips from a year of phone recordings differ: orange living-room light, dark evening shots, flat hazy outdoor
footage, and phone colours that look dull next to each other on a TV. This skill makes them sit together without
a "look": a few measured corrections per cut, the same saturation everywhere.

Run the scripts through the launcher, with the Bash tool: `${CLAUDE_SKILL_DIR}/scripts/run <script.py> [args]`.
The skill allows exactly that command, so it runs in auto mode; calling a script another way gets refused there.
If a launcher command is refused after a new message from the user, invoke this skill again. Give every path as
an absolute path. The project folder is described in `references/project-folder.md`; this skill needs its
`cutlist.md`.

## Before you start, find out

- The project folder (`<project>`).
- Cuts whose colour is the point (party lights, a sunset, candle light): they keep their look and get only the
  saturation (`project.json` `color.keep`). Ask if you are unsure.

## Steps

### 1. Measure and propose

```bash
${CLAUDE_SKILL_DIR}/scripts/run grades.py --project <project>
```

Read `analysis/color.md` and look at `analysis/grade_check.jpg` (before | after). Check against
`references/grading.md`: skin should look natural after "cooler", a "brighter" clip must not show noise or clip
the sky, and green or blue scenes (grass, pool, snow in shade) must not have been "corrected".

### 2. Agree with the user

Show the check image and the table. Change `project.json` `color` (saturation, `keep`) and run it again, or
note a manual change for a single cut. The values in `grades.json` are applied in Resolve by `resolve-edit`
(Color page or the bridge's grade tool), and the edit sheet lists them per clip.

The final look is judged on the render, on the TV it will be shown on when possible: phone and monitor screens are
brighter and more saturated than most TVs in their default mode.
