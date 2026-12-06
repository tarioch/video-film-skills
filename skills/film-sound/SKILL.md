---
name: film-sound
description: Sound for a film edited from phone or camera clips - measure each cut's loudness and level the clips to a common target, judge clip sound (speech, instrument tuning versus playing, wind noise) to place cuts or mute useless sound, and build one music bed for the whole film that ducks under the clips' own sound, carries clips without usable sound and stays silent under singing or music. Uses ffmpeg (EBU R128) and Python with numpy (via uv). Works on a film-plan project folder.
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/run *)
---

# Sound

Phone clips range from whispering to shouting, music is a separate file, and the mix has to work on a TV. This
skill sets a gain per cut, decides with the user where the clips' own sound is worth keeping, and renders a single
music bed that does the ducking by itself, so the editor only places one audio file and sets clip volumes.

Run the scripts through the launcher, with the Bash tool: `${CLAUDE_SKILL_DIR}/scripts/run <script.py> [args]`.
The skill allows exactly that command, so it runs in auto mode; calling a script another way gets refused there.
If a launcher command is refused after a new message from the user, invoke this skill again. Give every path as
an absolute path. The project folder is described in `references/project-folder.md`; this skill needs its
`timeline.json` (from `film-plan`'s `fcpxml.py`).

## Before you start, find out

- The project folder (`<project>`) and the music: which tracks, for which chapters (`project.json`
  `sound.music`). Use only music the user has the right to use in this film; ask where it will be shown.
- Chapters with their own music or singing (birthdays, a concert, a dance): the bed stays silent there
  (`sound.mute_bed`).

## Steps

### 1. Measure and level the clips

```bash
${CLAUDE_SKILL_DIR}/scripts/run loudness.py --project <project>
```

`audio.json` gets a gain per cut towards `clip_lufs` (default -18 LUFS). Read `analysis/audio.md` and point out
cuts that are very quiet (gain near +15 dB: mostly noise when lifted) or that have no sound.

### 2. Judge the clip sound

Listen with the numbers: for cuts where the sound might be useless or might decide the cut (an instrument, someone
talking, wind):

```bash
${CLAUDE_SKILL_DIR}/scripts/run clipsound.py --project <project> --file <name> --from <m:ss> --to <m:ss>
```

`references/judging-sound.md` explains the patterns. Propose per chapter: keep the clip sound, mute it
(`sound.mute_clip`, the bed carries it loud), or move a cut's in/out (back to `film-plan`). The user decides;
then run `loudness.py` again so `audio.json` has the modes.

### 3. Music bed

```bash
${CLAUDE_SKILL_DIR}/scripts/run musicbed.py --project <project>
```

It prints each part with its timecodes and warns when a track is shorter than its part. Have the user listen to
`analysis/preview_mix.m4a` (clips at their gains plus the bed): music too loud under speech, a gap where a
track ended, or music under a chapter that has its own singing are the usual findings. Change
`project.json` `sound` (`bed_db`, `duck_db`, parts, `mute_bed`) and run it again.

The bed goes on its own audio track at the timeline start (the `resolve-edit` skill), and the clip volumes come
from `audio.json` (the edit sheet lists them). After a cut changes, run `fcpxml.py` (`film-plan`), then step 1
and step 3 again: the bed is tied to the timecodes.

### 4. The final mix

The film's own peaks are handled at delivery: `film-deliver` checks the rendered file for clipping and limits it.
A limiter on Resolve's main bus is fine as a first line, but it did not catch every peak in practice: do not rely
on it alone.
