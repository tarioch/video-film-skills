# Video film skills

Claude skills for making a family or holiday film from a year of phone clips with
[DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve) (Free is enough) and ffmpeg: Claude
reviews the footage, proposes cuts, zooms and titles for you to agree, levels the sound and builds a music bed,
evens out the colour, does the edit in Resolve, and delivers an MP4 that plays on any TV.

| Skill | What it does |
|---|---|
| [`film-plan`](skills/film-plan/SKILL.md) | Inventory and review of the footage (contact sheets, overviews, loudness), the cut list with chapters, titles and zooms, storyboards to agree on it, and the timeline as FCPXML |
| [`film-upscale`](skills/film-upscale/SKILL.md) | Real-ESRGAN 4x upscaling of the cuts that get a strong zoom, with a sync and quality check |
| [`film-sound`](skills/film-sound/SKILL.md) | Clip loudness and gains, judging clip sound (speech, tuning, wind), one music bed for the film that ducks, carries and stays silent where it should |
| [`film-color`](skills/film-color/SKILL.md) | Measured colour corrections per cut as ASC-CDL, with before/after frames |
| [`resolve-edit`](skills/resolve-edit/SKILL.md) | Import, backup timeline, music, volumes, zoom keyframes, grades, titles and review changes in Resolve, from an edit sheet with timecodes |
| [`film-deliver`](skills/film-deliver/SKILL.md) | MP4 straight from Resolve (H.264 High 4.1, ~15 Mbit/s, AAC), then a check of the file and a repair without re-encoding the picture |

The skills hand work over through a project folder (`project.json`, `cutlist.md` and the files the steps write,
see [project-folder.md](skills/film-plan/references/project-folder.md)), so each step can be redone on its own,
for instance after the family has watched a first version.

## How it goes

1. `film-plan`: point Claude at the footage folder. It lists the clips by date and proposes chapters, reviews each
   chapter's clips and writes a cut list with what it chose and skipped, and shows you storyboards until you agree.
   It picks zoom centres from gridded frames and checks them in a preview.
2. `film-upscale` for the strongly zoomed cuts (about 7 minutes per 10 s cut on a mid-range GPU).
3. `film-plan` builds the timeline; `film-sound` levels the clips, finds useless clip sound and renders the music
   bed with a preview mix to listen to; `film-color` proposes a correction per cut.
4. `resolve-edit` imports the timeline and applies everything, through a Resolve MCP bridge where one works and
   the Resolve user interface (computer use) where not. You watch it and list changes; they go through the cut
   list again.
5. `film-deliver` renders and checks the MP4.

## Install

In Claude Code, add this repository as a plugin marketplace and install the plugin, which brings all six skills:

```text
/plugin marketplace add tarioch/video-film-skills
/plugin install video-film@video-film-skills
```

Or copy a skill folder from `skills/` into `~/.claude/skills/` (personal) or `.claude/skills/` (one project).

The skills run their scripts through a launcher, `scripts/run`, which their `allowed-tools` allow, so they also
work in Claude Code's auto mode, which refuses scripts it doesn't know. The launcher needs bash (on Windows, the
Git Bash that Claude Code uses). Install the plugin yourself: in auto mode, Claude Code refuses to add a
marketplace or install a plugin on Claude's own initiative.

## Requirements

- ffmpeg and ffprobe on the PATH.
- [uv](https://docs.astral.sh/uv/): the launcher runs the scripts with `uv run --script`, which provides numpy and
  Pillow from their inline metadata. Without uv it uses `python3` (3.11 or newer), which then needs numpy and
  Pillow installed.
- `film-upscale`: [Real-ESRGAN ncnn-vulkan](skills/film-upscale/references/install.md) and a GPU with Vulkan.
- `resolve-edit`, `film-deliver`: DaVinci Resolve 18 or newer. A Resolve MCP bridge or computer use lets Claude
  work in Resolve itself; without them Claude gives you the steps and values.
- Music you have the right to use in the film.

## What the skills run and connect to

The scripts are plain Python and bash in this repository and run locally. They read your footage and music and
write only into the project folder (and, for `film-deliver finish`, the output file you name). They run ffmpeg,
ffprobe and, in `film-upscale`, Real-ESRGAN. uv downloads numpy and Pillow from PyPI on first use. No script
sends telemetry or contacts any other service; the footage never leaves your machine through the scripts.
Claude itself looks at contact sheets and frames the scripts make, as part of your conversation.

## Privacy

The plugin collects no data and has no server of its own: everything runs on your machine, and the only download
is the Python packages listed above. Questions and bug reports go to the
[issue tracker](https://github.com/tarioch/video-film-skills/issues).

## License

[MIT](LICENSE).
