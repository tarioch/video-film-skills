# The project folder

All film skills work on one project folder. The skills hand work over only through the files in it, so a step can
be redone without the others and each skill can be used alone. The source footage stays where it is: the folder
only points to it.

| File | Written by | Read by |
|---|---|---|
| `project.json` | you, with `film-plan` | all |
| `cutlist.md` | you, with `film-plan` | all |
| `zooms.json`, `analysis/zoom_check.jpg` | `film-plan` (`zooms.py`) | `resolve-edit` |
| `upscaled/<file>_<start>.mp4`, `upscaled/index.json` | `film-upscale` | `film-plan` (`fcpxml.py`) |
| `timeline.json`, `<name>.fcpxml` | `film-plan` (`fcpxml.py`) | `film-sound`, `resolve-edit`, `film-deliver` |
| `audio.json` | `film-sound` (`loudness.py`) | `film-sound` (`musicbed.py`), `resolve-edit` |
| `music/music_bed.wav` | `film-sound` (`musicbed.py`) | `film-plan` (`fcpxml.py`), `resolve-edit` |
| `grades.json` | `film-color` (`grades.py`) | `resolve-edit` |
| `titles/*.mov` | `resolve-edit` (`titles.py`) | `resolve-edit` |
| `edit_sheet.md` | `resolve-edit` (`edit_sheet.py`) | you, in Resolve |
| `analysis/` | every step: contact sheets, storyboards, check images, preview mixes | you |

The usual order: plan the cuts and zooms, upscale, build the timeline, sound, colour, edit in Resolve, deliver.
After changing `cutlist.md`, run `fcpxml.py` again (it rewrites `timeline.json`), then the steps that read it.

## project.json

```json
{
  "title": "Family film 2025",
  "media": "D:/Videos/2025",
  "ext": ".mp4",
  "fps": "30000/1001",
  "width": 1920,
  "height": 1080,
  "tc_start": "01:00:00:00",
  "chapters": {
    "01 Birthdays": ["VID_20240316_101530", "VID_20240322_174205"],
    "02 Climbing": ["VID_20240406_142210"]
  },
  "timeline": {"title_sec": 5, "end_sec": 6, "xf_chapter": 15, "xf_in": 15, "xf_out": 30},
  "upscale": {"esrgan": "C:/tools/realesrgan/realesrgan-ncnn-vulkan.exe", "model": "realesrgan-x4plus"},
  "sound": {
    "clip_lufs": -18, "bed_db": -11, "loud_db": 0, "duck_db": -7,
    "music": [
      {"from": "title", "track": "D:/Music/opening.mp3"},
      {"from": "02", "to": "05", "track": "D:/Music/piece one.mp3"}
    ],
    "mute_clip": ["02"],
    "mute_bed": ["01", "13.2"]
  },
  "color": {"saturation": 1.1, "keep": ["13.3"]}
}
```

- `media`: the folder with the source files, absolute or relative to the project folder. Files are named in
  `cutlist.md` without the extension `ext`.
- `fps`, `width`, `height`, `tc_start`: the timeline. Timecodes are non-drop-frame.
- `chapters`: the source files per chapter, for the review scripts. The chapter id is the first word of the name.
- `timeline` (optional): the empty slot for the opening title and the closing title in seconds, and the cross-fade
  lengths in frames: between chapters, from the opening title into the film, and to black before the closing title.
- `upscale` (optional): the Real-ESRGAN ncnn-vulkan executable and model.
- `sound` (optional): target loudness of the clips (LUFS); the music bed's level under clips with sound, its level
  where it carries the film alone (opening title, clips without usable sound), and the ducking depth, in dB.
  `music` lists the music parts: `from`/`to` are chapter ids (`to` defaults to `from`), `"from": "title"` is the
  opening title slot. `mute_clip`: chapters or cuts (`02`, `02.3`) whose own sound is unusable, the bed carries
  them. `mute_bed`: chapters or cuts with their own music or singing, no bed under them.
- `color` (optional): saturation for every clip, and cuts whose look is the mood (party light) and only get the
  saturation.

## cutlist.md

```markdown
# Family film 2025 - cut list

## 01 Birthdays  (~1:39)

Title (opening): Family film | 2025
Title: Birthdays | January - April

| # | File | In | Out | Len | What | Zoom |
|---|------|----|-----|-----|------|------|
| 1 | VID_20240316_101530 | 0:03 | 0:17 | 14s | Blowing the candles | none |
| 2 | VID_20240316_112004 | 0:20 | 0:34 | 14s | Singing in the living room | push 1.0->1.35 @0.58,0.37 singer |
| 3 | VID_20240406_143318 | 0:00 | 0:12 | 12s | Climber near the top | push 1.0->1.8 @0.45,0.30 [upscale] |

Skipped: free notes are fine anywhere, only the lines above are read.
```

- A chapter is a `## ` heading: its id is the first word (`01`), the rest is its name, a trailing `(...)` is
  ignored. Chapters play in the order of the file, cuts in the order of the table.
- `Title:` is a chapter title over the chapter's first clip, `main | small line`. `Title (opening):` is a title
  card in an empty slot before the first clip, `Title (closing):` one on black after the last clip.
- In and Out are source times (`m:ss` or `m:ss.s`). `Len` and `What` are for you; `What` names the clip in
  the timeline.
- Zoom: `none`; `punch <z> @cx,cy` (static); `push <z0>-><z1> @cx,cy` (eased over the whole cut). `cx,cy` is the
  centre of the end window as fractions of the frame, x from the left and y from the top; text after it is a note.
  `[upscale]` marks a cut to upscale before zooming (small or distant subjects; not faces close up).
- A cut is named by chapter id and position: `01.2`.

## Files the steps write

`zooms.json`: one entry per zoomed cut: `cut`, `file`, `type`, `start_zoom`, `end_zoom`, `cx`, `cy` (moved inside
the frame at the end zoom), `upscaled`, `note`.

`upscaled/index.json`: `[{"file", "start", "end", "frames", "clip"}]`: `clip` in `upscaled/` holds the source file
from `start` to `end` seconds (a second of spare footage on each side of the cut), so its t=0 is source time `start`.

`timeline.json`:

```json
{"fps": "30000/1001", "tc_start": "01:00:00:00", "title_gap": 150, "end_gap": 180, "total": 17128,
 "transitions": [[150, 15], [2990, 15]],
 "cuts": [{"cut": "01.1", "chapter": "01 Birthdays", "file": "VID_20240316_101530", "what": "Blowing the candles",
           "media": "D:/Videos/2025/VID_20240316_101530.mp4", "upscaled": false, "media_in": 90, "tin": 3.003,
           "offset": 150, "dur": 420}]}
```

Frames at the timeline rate. `offset` counts from the timeline start (`tc_start`), `media_in` is the first frame used
in `media` (the upscaled clip or the source), `tin` the source time it shows. `transitions` are `[cut point, length]`.
`total` includes the title slots.

`audio.json`: per cut `{"lufs", "peak", "gain_db", "mode"}`; `mode` is `clip` (use the clip's sound at `gain_db`),
`mute` (`mute_clip`) or `none` (the file has no sound). `lufs`/`peak` are `null` without sound.

`grades.json`: per cut `{"cut", "file", "slope", "offset", "power", "saturation", "notes"}`: ASC-CDL values, `slope`,
`offset` and `power` as `"r g b"`.
