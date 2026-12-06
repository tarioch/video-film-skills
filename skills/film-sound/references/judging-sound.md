# Judging clip sound

`clipsound.py` prints a line per second: level (dB RMS), note onsets, the three strongest pitch classes and how
tonal the second is (share of the strongest pitch class, 0 to 1). Patterns that held up:

| Sound | Level | Onsets/s | Pitch classes | Tonal |
|---|---|---|---|---|
| Playing an instrument | steady | 2-8 | change from second to second, follow a key | 0.2-0.4 |
| Tuning | bursts with pauses | 0-2 | the same one or two, repeated | high in the bursts |
| Speech | rises and falls | 3-6 | spread out | below 0.2 |
| Singing (group) | steady, loud | 1-4 | stable over a few seconds | 0.2-0.3 |
| Wind, handling noise | high, uneven | 0-1 | random | below 0.15 |
| Room tone, silence | below -45 dB | 0 | random | - |

Decisions that came up:

- A first clip that is mostly tuning: drop it, or start where the onsets and changing pitch classes begin.
- A clip that ends with someone talking about the recording ("did you get that?"): end the cut before the speech
  starts; find the second where the level and onsets jump and the tonal value drops.
- Climbing walls, farm animals, outdoor sports: the sound is mostly wind and distant voices. Mute it and let the
  bed carry the clip at `loud_db`.
- Birthday singing, school concerts, dancing to music: the clip sound is the point. Keep it and silence the bed
  (`mute_bed`); two pieces of music on top of each other sound like a mistake.

Always check by listening to a few seconds of the preview mix too: the numbers find the places, the ear decides.
