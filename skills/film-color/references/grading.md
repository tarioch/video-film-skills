# Grading rules

`grades.py` measures three frames per cut. Luma is 0..1 (BT.709, full range); the cast is the mean Cb/Cr in 8-bit
units (like ffmpeg's `signalstats` U/V minus 128): positive V is red/orange, negative U is yellow/orange.

| Rule | Condition | Correction |
|---|---|---|
| Saturation | every clip | 1.10 (`color.saturation`): phone footage looks dull next to TV material |
| Warm indoor light | V > +8 and U < -4 | per-channel slope moving the mid-tones 40 % towards neutral |
| Dark | mean luma < 0.27 | gain up to 1.35 (towards a mean of 0.36) and power 0.9 (lifts shadows) |
| Flat | 10-90 % luma range < 0.5 | contrast 1.12 around mid grey (slope 1.12, offset -0.054) |
| Keep | cut or chapter in `color.keep` | saturation only |

Why only these:

- Only warm casts are corrected. Measured green or blue "casts" were grass, water, pool tiles or snow: the scene,
  not the light. Correcting them turns grass grey.
- 40 % towards neutral, not 100 %: indoor evening light is supposed to look warm, just not orange.
- Dark clips get a limited gain: phone footage shot in the dark is noisy, and more gain shows the noise.
- Party or stage light is the mood of the scene: put it in `keep`.

## In Resolve

ASC-CDL maps to the Color page's primaries: slope is Gain, offset is Offset, power is Gamma (per channel), and
saturation is Saturation. The Resolve scripting API sets CDL values directly (`TimelineItem.SetCDL`), which is
what a Resolve bridge's grade tool uses. Grade on a node of its own so it can be switched off to compare.
