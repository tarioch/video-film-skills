# Resolve recipes

Tested in DaVinci Resolve 21 (Free) on Windows; keyboard shortcuts are the defaults.

## Through a bridge (Resolve scripting API)

What a Resolve MCP bridge does reliably: status, project and timeline lists, opening a timeline, setting the
playhead, frame grabs, importing media, saving, rendering with a preset and render status. What failed or timed
out in practice on Free: whole-timeline overviews of long timelines, clip operations (split, delete, transforms)
and duplicating a timeline through the API. For those, use the user interface. If a playhead or context call is
refused because the "session/context changed", call the bridge's status tool once and try again.

## Navigating

- Jump to a timecode: click the timeline, type the 8 digits (`01023015`) and Return.
- Zoom the timeline with the zoom slider above the track headers; Ctrl+= stopped responding at times.
- Clicking the name of a bin that is already selected starts a rename: Escape cancels it.

## Editing

- Duplicate a timeline: Media Pool, right-click the timeline > Duplicate Timeline. Work in the copy.
- Ripple delete a clip: select it, Shift+Backspace. Lock the music track first (lock icon in its header), or the
  music bed is cut and shifts against the picture.
- Insert a new piece of a source: open it in the source viewer, type the in timecode + Return, I, type the out
  timecode + Return, O, put the playhead on the edit point in the timeline, F9 (insert).
- Select only the audio of a clip: Alt+click it. D disables (mutes) the selection.
- Put a media pool clip on a new track: select it, playhead at the position, F12 (Place on Top) creates a new
  track. Dragging a clip quickly from the media pool sometimes does nothing; F12 is reliable.
- Cross-dissolve: V selects the nearest edit point, Ctrl+T adds the standard transition. It lands end-aligned
  and 1 s long (or shorter, limited by handles): set Alignment to Center and the duration (e.g. 15 frames) in the
  Inspector.

## Transforms

- Zoom and Position in Inspector > Transform. Position is in timeline pixels; Y positive moves the picture up.
  `edit_sheet.py` computes them: X = (0.5 - cx) * width * zoom, Y = (cy - 0.5) * height * zoom, with cx, cy the
  centre of interest as fractions of the frame (y from the top).
- For a push, a keyframe a few frames inside each end of the clip (8 frames by default), so the move does not jump
  during a cross-fade. Ease in and out on both keyframes.
- An upscaled 4K clip in a 1080p timeline is scaled to fit, so the same values apply.

## Rendering

- A muted or disabled track that is longer than the film still extends the render: set In/Out on the timeline (or
  the render range) to the film, or trim the track.
