---
name: film-upscale
description: Upscale the cuts of a film that get a strong zoom (small or distant subjects) with Real-ESRGAN ncnn-vulkan on any Vulkan GPU, so the zoomed picture stays sharp, and check the result for sync and quality. Reads the [upscale] cuts from the cut list of a film project (film-plan skill), writes upscaled clips the timeline builder picks up. Uses ffmpeg and Real-ESRGAN, Python with numpy and Pillow (via uv).
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/run *)
---

# Upscale zoomed cuts

A phone clip zoomed 1.8x shows a 1067x600 window of a 1080p frame, scaled up again: soft. Real-ESRGAN makes a 4x
clip of just the cut (with a second of spare footage on each side), so the zoom crops real pixels. It runs between
planning the cuts and building the timeline: `film-plan`'s `fcpxml.py` uses an upscaled clip where one exists.

Run the scripts through the launcher, with the Bash tool: `${CLAUDE_SKILL_DIR}/scripts/run <script.py> [args]`.
The skill allows exactly that command, so it runs in auto mode; calling a script another way gets refused there.
If a launcher command is refused after a new message from the user, invoke this skill again. Give every path as
an absolute path. The project folder is described in `references/project-folder.md`.

## Before you start, find out

- The project folder (`<project>`), with `cutlist.md` and cuts marked `[upscale]` and zoom centres set.
- Where `realesrgan-ncnn-vulkan` is (`project.json` `upscale.esrgan`). If it is not installed, tell the user how
  to get it (`references/install.md`) and wait: do not download it yourself without asking.
- Free disk space: the frames of one cut take a few GB while it runs (`--work` puts them elsewhere).

## Steps

### 1. See what it takes

```bash
${CLAUDE_SKILL_DIR}/scripts/run upscale.py --project <project> --dry-run
```

Lists the cuts and estimates the time (roughly 1.4 s per frame on a mid-range GPU: 7 minutes for a 10 s cut). Tell
the user the estimate; for more than a few cuts run it in the background.

### 2. Upscale

```bash
${CLAUDE_SKILL_DIR}/scripts/run upscale.py --project <project>
```

Run it in the background and check its output now and then; it prints one line per cut. It skips clips that exist,
so after an interruption (or an error such as a locked file) run it again. A cut whose in/out changed later
needs its clip deleted (ask first) so it is made again.

### 3. Check

```bash
${CLAUDE_SKILL_DIR}/scripts/run upscale_check.py --project <project>
```

Every clip should report offset 0. An offset of 1 can come from seeking in a variable frame rate phone file:
compare a moving detail in source and clip frame by frame before redoing it. Larger offsets mean the clip is
shifted against the source and has to be made again. Look at `analysis/upscale_check.jpg` (source window left, upscaled right): the upscaled side should be
sharper without painted-looking faces or textures. Where it looks worse, remove the `[upscale]` tag (and lower the
zoom) instead. Then build the timeline with `film-plan` (`fcpxml.py`): it reports how many upscaled clips it used.
