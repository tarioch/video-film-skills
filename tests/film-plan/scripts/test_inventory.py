from datetime import datetime
from pathlib import Path

import inventory


def test_recording_time_from_name_or_metadata():
    assert inventory.recorded(Path("VID20240316101530.mp4"), {}) == datetime(2024, 3, 16, 10, 15, 30)
    assert inventory.recorded(Path("PXL_20240705_131737123.mp4"), {}) == datetime(2024, 7, 5, 13, 17, 37)
    assert inventory.recorded(Path("clip.mp4"), {"created": "2025-03-01T10:00:00.000000Z"}) == datetime(2025, 3, 1, 10)
    assert inventory.recorded(Path("clip.mp4"), {}) is None


def test_groups_break_at_gaps():
    t = [datetime(2025, 1, 1), datetime(2025, 1, 2), datetime(2025, 2, 1)]
    rows = [(Path(f"{i}"), {}, x) for i, x in enumerate(t)]
    assert [len(g) for g in inventory.groups(rows, 2)] == [2, 1]
