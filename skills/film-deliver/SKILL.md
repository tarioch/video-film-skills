---
name: film-deliver
description: Render a finished film from DaVinci Resolve straight to an MP4 that plays everywhere (H.264 High, level 4.1, about 15 Mbit/s, AAC, faststart - for TVs, Jellyfin/Plex, Chromecast and phones), then check the file (streams, level, bitrate, timecode track, length, loudness, clipping, black tail) and repair what the check finds with ffmpeg without re-encoding the picture. Uses ffmpeg/ffprobe and Python (via uv); Resolve through a Resolve MCP bridge or its Deliver page. Works on a film-plan project folder.
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/run *)
---

# Deliver

Render once, directly to the MP4 that gets watched, and prove that it is right. An intermediate master (ProRes,
DNxHR, or Resolve's "H.264 Master" MOV) only pays off when the film is graded or encoded again elsewhere; for a
family film it doubles the render time and the disk space. `references/targets.md` explains the settings.

Run the script through the launcher, with the Bash tool: `${CLAUDE_SKILL_DIR}/scripts/run delivery.py ...`.
The skill allows exactly that command, so it runs in auto mode; calling a script another way gets refused there.
If a launcher command is refused after a new message from the user, invoke this skill again. Give every path as
an absolute path.

## Before you start, find out

- The project folder (`<project>`, with `timeline.json`) and the Resolve timeline to render (the edited copy,
  not the backup). The user has watched it and said to render: never start a render without that.
- Where the file goes and what it is played on. The defaults suit TVs and media servers; for a phone-only or
  web upload the same file works.

## Steps

### 1. Render settings

```bash
${CLAUDE_SKILL_DIR}/scripts/run delivery.py settings --project <project>
```

It prints the Deliver page settings with the In/Out range of the film. Set In/Out to exactly that range: a track
longer than the film (an old music track, even muted) otherwise extends the render with black. Render through a
Resolve bridge's render tool if one is connected and it can take these settings (a custom preset saved once on
the Deliver page works well), else on the Deliver page. Follow the render's progress; a 10 minute film takes
roughly 5 to 20 minutes.

### 2. Check

```bash
${CLAUDE_SKILL_DIR}/scripts/run delivery.py check <file> --project <project> --decode
```

Every line should be OK. Typical findings straight out of Resolve: a timecode (data) track, no faststart, level
5.x when the bitrate is not restricted, sample peaks at or above 0 dBFS (clipping on loud cheering or singing:
the main bus limiter did not catch every peak), and a length longer than the timeline (render range).

### 3. Repair (only if the check fails)

```bash
${CLAUDE_SKILL_DIR}/scripts/run delivery.py finish <file> <fixed file> --duration <timeline seconds>
```

Copies the picture, limits the sound to -1.5 dBFS and encodes it as AAC 256k, drops the timecode track, writes
faststart, and cuts to `--duration` when the render ran long. Only for a wrong level, bitrate or codec add
`--video encode` (H.264 High 4.1, CRF 18, max 20 Mbit/s; takes about as long as the film). Run `check` on the new
file. Ask before deleting the original render, and keep the Resolve project: it is the master.

### 4. Hand over

Tell the user the file, its size, length and loudness, and what was repaired. Look at a few frames (start, middle,
end) and listen to the loudest passage before calling it done.
