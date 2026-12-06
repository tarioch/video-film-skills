---
name: film-plan
description: Plan a family or holiday film from a folder of phone or camera clips - review the footage with contact sheets, overviews and loudness profiles, decide chapters, cuts, titles and zooms with the user in a cut list, check them in storyboards and zoom previews, and build the timeline as FCPXML for DaVinci Resolve. Uses ffmpeg/ffprobe, Python with numpy and Pillow (via uv). Use to start a film, to change cuts after a review, or to rebuild the timeline.
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/run *)
---

# Plan the film

Turn a folder of clips into a cut list the user agreed to, and a timeline Resolve can import. Everything is written
to a project folder that the other film skills read (`references/project-folder.md`): `film-upscale`,
`film-sound`, `film-color`, `resolve-edit`, `film-deliver`.

Run the scripts through the launcher, with the Bash tool: `${CLAUDE_SKILL_DIR}/scripts/run <script.py> [args]`.
The skill allows exactly that command, so it runs in auto mode; calling a script another way gets refused there.
If a launcher command is refused after a new message from the user, invoke this skill again. The launcher uses
`uv` when it is installed (it fetches numpy and Pillow itself), otherwise `python3` with those installed. Give every
path as an absolute path. ffmpeg and ffprobe must be on the PATH.

## Before you start, find out

- The folder with the footage, and where the project folder should be (`<project>` below; not inside a git
  repository of skills or code: it holds the user's own material).
- The film's length and audience (a 10 minute year film for the family plays differently than a 3 minute clip),
  the language of titles, and anything that must or must not be in it.
- Write `project.json` (`references/project-folder.md`): `title`, `media`, the timeline format (default
  1920x1080 at 29.97, timecode from 01:00:00:00).

## Steps

### 1. Inventory and chapters

```bash
${CLAUDE_SKILL_DIR}/scripts/run inventory.py --project <project>
```

`analysis/inventory.md` lists every file by recording time, grouped where days lie between them. Propose chapters
(an event, a trip, a season) and put them into `project.json` `chapters`, numbered `01`, `02`, ... in film order.
Ask the user about groups you cannot place.

### 2. Review each chapter

```bash
${CLAUDE_SKILL_DIR}/scripts/run review.py --project <project> --chapter <id>
```

Look at `overview.jpg` and the contact sheets (Read the images), and read `summary.md` (sound, loud passages, scene
changes). For a precise in or out point, look at a stretch frame by frame:

```bash
${CLAUDE_SKILL_DIR}/scripts/run sheet.py --project <project> --file <name> --from <m:ss> --to <m:ss> --step 0.5
```

Choose the cuts as `references/cutting.md` describes and write them into `cutlist.md`, chapter by chapter. Note
what you skipped and why under each table, and list open questions (a clip you cannot place, a scene you are
unsure about) for the user instead of deciding them silently.

### 3. Storyboards: review with the user

```bash
${CLAUDE_SKILL_DIR}/scripts/run storyboard.py --project <project>
```

One image per chapter with four frames per cut. Show them to the user with the open questions and the running
time, and change `cutlist.md` until they agree. Nothing is built before that.

### 4. Zooms

```bash
${CLAUDE_SKILL_DIR}/scripts/run zooms.py --project <project> --grid
```

For every cut whose Zoom column is not `none`, the grid shows in, middle and out frames with a 10 % grid. Read
the centre of the subject at the end of the cut and add it as `@cx,cy` (fractions, y from the top), then:

```bash
${CLAUDE_SKILL_DIR}/scripts/run zooms.py --project <project>
```

Check `analysis/zoom_check.jpg`: the end window must hold the subject with room above the head. Fix the centre
or the zoom and run it again. Mark cuts zoomed beyond about 1.5x on small or distant subjects with `[upscale]` and
hand them to the `film-upscale` skill before step 5.

### 5. Build the timeline

```bash
${CLAUDE_SKILL_DIR}/scripts/run fcpxml.py --project <project> --name "<timeline name>"
```

It reports the clip count, length, end timecode, how many upscaled clips it used, and in/out points it moved to
make room for a cross-fade. The user imports `<name>.fcpxml` in Resolve (File > Import > Timeline) or the
`resolve-edit` skill does. Next: `film-sound` (needs `timeline.json`) and `film-color`, in either order.

## After a review of the cut

Change `cutlist.md` (keep a copy of the previous version), run `storyboard.py` for the chapters that changed and
`fcpxml.py` again, then the steps that read `timeline.json` (music bed, edit sheet). In a timeline that already
has edits in Resolve, apply the change there with `resolve-edit` instead of importing again: the new
`timeline.json` gives the timecodes.
