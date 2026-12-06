import upscale
import upscale_check


def test_replace_when_free(tmp_path, monkeypatch):
    tmp, out = tmp_path / "a.part.mp4", tmp_path / "a.mp4"
    tmp.write_bytes(b"x")
    calls = []
    real = type(tmp).replace

    def flaky(self, target):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("locked")
        return real(self, target)

    monkeypatch.setattr(type(tmp), "replace", flaky)
    monkeypatch.setattr(upscale.time, "sleep", lambda s: None)
    upscale.replace_when_free(tmp, out)
    assert out.read_bytes() == b"x" and len(calls) == 3


def test_jobs_on_real_media(film_project):
    p = upscale.proj.Project(film_project)
    text = (film_project / "cutlist.md").read_text(encoding="utf-8")
    (film_project / "cutlist.md").write_text(text.replace("@0.6,0.4 ball", "@0.6,0.4 ball [upscale]"), encoding="utf-8")
    try:
        (job,) = upscale.todo(p, 1.0)
    finally:
        (film_project / "cutlist.md").write_text(text, encoding="utf-8")
    assert (job["cut"], job["start"], job["clip"]) == ("01.2", 0.0, "clip_b_0.0.mp4")
    assert abs(job["end"] - 6.0) < 0.1  # out 0:05 + 1 s, limited by the file


def test_best_offset():
    assert upscale_check.best_offset({-1: 9.0, 0: 1.0, 1: 8.0}) == 0


def test_verdict():
    assert upscale_check.verdict(0) == ""
    assert "by eye" in upscale_check.verdict(-1)
    assert "make it again" in upscale_check.verdict(2)
