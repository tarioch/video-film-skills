# Choosing cuts

What made the cuts work in practice, for a family film of about 8 to 12 minutes from phone clips.

## Length

- A cut is 5 to 15 seconds. Longer only while something happens (a performance, a run down the slope); a static
  shot is used up after 6 to 8 seconds.
- A chapter is 30 seconds to 2 minutes. Repetition is the main reason a chapter drags: two clips of the same
  action (rope skipping, a slide, another round on the carousel) need a reason to both be there; keep the better
  one and say which you dropped.
- Add the cut lengths up per chapter in the heading (`## 03 Skiing  (~1:20)`) so the running time stays visible.

## Picking the moment

- Start just before the action and end when it resolves (the candles are out, the skier is through the finish).
  Avoid starts in the middle of a pan and ends on a camera move away.
- Skip: shaky walking shots, the camera pointing at the floor, long waits, the first seconds of a recording
  (often the press of the button) and the last (the hand reaching for it).
- Listen as well: speech, instrument tuning, wind noise or someone talking about the camera can make a good
  picture unusable or decide where a cut ends. The `film-sound` skill's `clipsound.py` tells tuning from
  playing and shows where speech starts.
- Portrait clips play pillarboxed. Use them when the content is worth it, not as filler.

## Zooms

- `punch <z>`: a static crop for the whole cut, 1.1 to 1.3, to remove clutter or bring a subject forward.
- `push <a>-><b>`: a slow zoom over the whole cut, 1.0 to 1.3-1.8, for distant subjects (a climber, a skier, a
  child on stage) or to add movement to a static shot.
- Phone footage is sharp enough for about 1.3x at 1080p. Beyond about 1.5x on small subjects mark the cut
  `[upscale]`. Faces close up upscale badly: zoom less instead.
- Keep room above heads at the end zoom, and check that the subject does not leave the window during the cut
  (look at the middle and the out frame of the grid, not only the in frame).

## Titles

- One opening title card (film title and year), short chapter titles over the first clip of a chapter (name and a
  small line: place, month), and a closing title on black. Keep chapter titles to a few words.

## Asking the user

Things to ask rather than decide: clips that do not fit any chapter, people who might not want to be in the film,
private moments, and which of two similar takes is the better one when it depends on who is in them.
