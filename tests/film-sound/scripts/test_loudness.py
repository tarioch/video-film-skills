import loudness
import project_sound as proj

EBUR128 = """[Parsed_ebur128_0 @ 0x1] Summary:

  Integrated loudness:
    I:         -21.3 LUFS
    Threshold: -31.4 LUFS

  True peak:
    Peak:       -2.5 dBFS
"""


def test_parse_ebur128():
    assert loudness.parse_ebur128(EBUR128) == (-21.3, -2.5)
    assert loudness.parse_ebur128("    I:         -70.0 LUFS\n    Peak:       -inf dBFS") == (None, None)


def test_gain_is_capped():
    assert loudness.gain(-21.3, -18) == 3.3
    assert loudness.gain(-45, -18) == 15.0
    assert loudness.gain(-1, -18) == -15.0


def test_matches_chapter_or_cut():
    cut = proj.Cut("02", 3, "f", 0, 1, "", "none")
    assert loudness.matches(cut, ["02"]) and loudness.matches(cut, ["02.3"])
    assert not loudness.matches(cut, ["02.1", "03"])
