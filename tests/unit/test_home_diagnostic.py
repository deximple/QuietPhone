"""The full-sized OCR diagnostic is synthetic even with a live mirror present."""

from types import SimpleNamespace

import pytest
from tests.unit.test_operating_path import World, tok

from quietphone.backends import vision_diagnostic as diag


def test_home_opt_in_requires_ocr(tmp_path):
    w = World(tmp_path).armed()
    reply, code = w.run("doctor", "--home")
    assert code == 2 and reply["code"] == "USAGE"
    assert not w.reads and not w.sent


@pytest.mark.parametrize("fail", ["none", "timeout", "missing", "weak", "duplicate", "late"])
def test_full_size_diagnostic_never_tries_a_window(monkeypatch, tmp_path, fail):
    w = World(tmp_path).armed()
    w.platform._services.doctor_readers = lambda: {}
    calls = []
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(diag, "time", SimpleNamespace(monotonic=lambda: clock.now))
    monkeypatch.setattr(diag, "_sample", lambda: b"small")
    monkeypatch.setattr(diag, "_portrait", lambda: b"full", raising=False)

    class Reader:
        def read(self, data, width, height, kind, box, *, deadline):
            calls.append((data, width, height, kind, deadline))
            if data == b"small":
                return [tok("Sample"), tok("테스트")]
            if len(calls) == 4:
                if fail == "timeout":
                    raise diag.errors.VisionTimeout("private text")
                clock.now += 13.0
            else:
                clock.now += 10 if fail == "late" else 0.11
            if fail == "missing":
                return [tok("설정"), tok("Photos")]
            words = [tok("설정"), tok("Maps", conf=0.1 if fail == "weak" else 1.0), tok("Photos")]
            return words + ([tok("Maps", conf=0.1)] if fail == "duplicate" else [])

        def close(self):
            calls.append("closed")

    monkeypatch.setattr(diag, "VisionProcess", Reader)
    reply, code = w.run("doctor", "--ocr", "--home")
    assert not w.reads and not w.sent
    assert calls[-1] == "closed" and "private text" not in str(reply)
    assert calls[3][0:4] == (b"full", 400, 866, "auto")
    assert len({row[-1] for row in calls[:4]}) == 1
    assert calls[0][-1] == 100 + diag.DIAGNOSTIC_SECONDS
    ocr = reply["data"]["ocr"]
    if fail == "none":
        assert not code and ocr["ready"] and ocr["synthetic"]
        assert ocr["timing_ms"]["home_first"] == 13000
        assert ocr["timing_ms"]["home_repeat"] == 110
        assert ocr["slow_start"] and calls[4][-1] == 121
    else:
        assert code and reply["code"] == "HOST_FAILURE"
        assert not ocr["ready"] and not reply["data"]["observation_ready"]
        assert ocr["timeout"] == (fail in ("timeout", "late"))
        assert ocr["failed_pass"] == ("home_repeat" if fail == "late" else "home_first")
        assert "home_repeat" not in ocr["timing_ms"]
        assert ("home_first" in ocr["timing_ms"]) == (fail == "late")
        assert len(calls) == (6 if fail == "late" else 5)


def test_home_diagnostic_repeat_never_gets_a_new_90_seconds(monkeypatch):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(diag, "time", SimpleNamespace(monotonic=lambda: clock.now))
    monkeypatch.setattr(diag, "_sample", lambda: b"small")
    monkeypatch.setattr(diag, "_portrait", lambda: b"full", raising=False)
    deadlines = []

    class Reader:
        def read(self, data, *args, deadline):
            deadlines.append(deadline)
            clock.now = 188
            return [tok(s) for s in ("Sample", "테스트", "설정", "Maps", "Photos")]

        def close(self):
            pass

    monkeypatch.setattr(diag, "VisionProcess", Reader)
    assert "home_repeat" in diag.measure(home=True)
    assert deadlines == [190] * 5


def test_human_diagnostic_reports_the_grid_and_a_slow_first_pass(monkeypatch, tmp_path):
    import io

    from quietphone.reporting import _details

    def simulate(*, home, completed):
        assert home
        assert completed == {}
        return {"first": 21, "repeat": 12, "fixed": 81, "home_first": 12000, "home_repeat": 88}

    monkeypatch.setattr(diag, "measure", simulate)
    world = World(tmp_path)
    result, code = world.run("doctor", "--ocr", "--home")
    output = io.StringIO()
    _details(result, output)
    assert not code and "home" in output.getvalue().lower()
    assert "12000 ms" in output.getvalue() and "88 ms" in output.getvalue()
    assert "live limit" in output.getvalue()
    assert not world.reads and not world.sent
