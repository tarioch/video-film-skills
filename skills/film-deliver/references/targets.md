# Delivery targets

One MP4 for TVs (Samsung, LG, Android/Google TV), media servers (Jellyfin, Plex, Emby), Chromecast, phones and
browsers, played without transcoding:

| | Target | Why |
|---|---|---|
| Container | MP4, faststart (moov before mdat) | MOV direct-plays on fewer TV apps; faststart starts streaming at once |
| Video | H.264 High, level 4.1 or lower, yuv420p 8 bit | decoded in hardware by every TV and stick of the last decade |
| Bitrate | about 15 Mbit/s (CRF 18 lands at 10-15 for phone footage), peaks under 20 | level 4.1 allows 50 Mbit/s, but streaming over Wi-Fi and server limits are lower |
| Frame rate | the timeline's, constant | |
| Audio | AAC-LC 256 kb/s, 48 kHz stereo | every TV decodes AAC; AC-3/E-AC-3 not needed for stereo |
| Loudness | -16 to -20 LUFS integrated, sample peak below -1 dBFS | at TV volume next to broadcast; clipping is audible on cheering and singing |
| Extra streams | none: no timecode (tmcd) track, no chapters from the editor | some players show the data stream or refuse the file |

Why not HEVC or a higher level: H.265 is smaller but not decoded by every browser and older stick, and the size
of a 10 minute film does not matter. A 4K export of 1080p phone footage only costs space.

Why not render a master first: Resolve's "H.264 Master" preset writes a MOV at level 5.x with 50+ Mbit/s and a
timecode track. Converting it to the target takes a second full encode. Rendering the target directly and
repairing the few remaining issues with `delivery.py finish` (stream copy) loses nothing.

Resolve notes:

- Resolve Free renders H.264 with its native encoder on Windows and with the system encoder on macOS; Studio adds
  the GPU encoders. "Restrict to 15000 Kb/s" keeps the level at 4.x; "Automatic" quality picks a level for a
  much higher bitrate.
- AAC is offered for MP4 on all platforms; pick the highest bitrate offered (256 or 320 kb/s).
- Set In/Out to the film: anything on any track beyond the last clip (even muted) is rendered as black otherwise.
