"""Keep accurate OCR while deferring unrelated framework wrappers in the child."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from quietphone.backends import native_vision


@pytest.mark.parametrize(
    "response", [False, (False, None), (False, object()), None, (), (True,), 1, "ok"]
)
def test_failures_and_unknown_results_never_yield_words(response):
    assert not native_vision._succeeded(response)


@pytest.mark.parametrize("response", [True, (True, None)])
def test_the_two_native_success_shapes(response):
    assert native_vision._succeeded(response)


@pytest.mark.parametrize("failure", ["bundle", "class", "runtime"])
def test_missing_lightweight_classes_use_the_standard_binding_before_processing(
    monkeypatch, failure
):
    monkeypatch.setattr(os, "uname", lambda: SimpleNamespace(machine="arm64"))
    bundle = SimpleNamespace(load=lambda: failure != "bundle")
    foundation = SimpleNamespace(NSBundle=SimpleNamespace(bundleWithPath_=lambda name: bundle))

    def lookup(name):
        if failure == "runtime":
            raise RuntimeError
        raise LookupError

    monkeypatch.setitem(sys.modules, "Foundation", foundation)
    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(lookUpClass=lookup))
    standard = SimpleNamespace(VNRecognizeTextRequest=1, VNImageRequestHandler=2)
    monkeypatch.setitem(sys.modules, "Vision", standard)
    assert native_vision._text_classes.__wrapped__() == (1, 2)


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires Apple Vision")
def test_isolated_reader_keeps_full_geometry_and_accuracy_across_a_detail_request(tmp_path):
    from tests.unit.test_native_vision import synthetic_page

    fixture = tmp_path / "generated.png"
    synthetic_page(fixture, scale=2)
    source = Path(native_vision.__file__).resolve().parents[2]
    code = """
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from quietphone.backends import native_vision as vision
frame=Path(sys.argv[2]).read_bytes()
first=vision.recognize_words(frame,400,866,'auto',None)
deferred='Quartz' not in sys.modules and 'Vision' not in sys.modules
assert first and any(t.text=='설정' and t.confidence>=0.5 for t in first)
vision.recognize_words(frame,400,866,'caption',(24,380,72,32))
assert 'Vision' in sys.modules
second=vision.recognize_words(frame,400,866,'auto',None)
assert first==second
assert vision._text_classes()[0].alloc().init().recognitionLevel()==sys.modules['Vision'].VNRequestTextRecognitionLevelAccurate
print(json.dumps({'deferred':deferred}))
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(source), str(fixture)],
        text=True,
        capture_output=True,
        timeout=30,
        check=True,
    )
    assert json.loads(result.stdout) == {"deferred": os.uname().machine == "arm64"}


@pytest.mark.parametrize("ready", [True, False])
def test_frame_arriving_during_preparation_takes_priority(monkeypatch, ready):
    import socket

    from quietphone.backends import vision_diagnostic, vision_worker

    reads = []
    a, b = socket.socketpair()

    def sample():
        if ready:
            a.sendall(b"new request")
        return b"sample"

    monkeypatch.setattr(vision_diagnostic, "_sample", sample)
    monkeypatch.setattr(native_vision, "recognize_words", lambda *args: reads.append(args))
    with a, b:
        vision_worker._warm(b)
        if ready:
            assert b.recv(11) == b"new request"
    assert reads == ([] if ready else [(b"sample", 400, 220, "auto", None)])


@pytest.mark.parametrize("arch", ["x86_64", "other"])
def test_unverified_architecture_uses_full_metadata_before_first_request(monkeypatch, arch):
    monkeypatch.setattr(os, "uname", lambda: SimpleNamespace(machine=arch))
    standard = SimpleNamespace(VNRecognizeTextRequest=1, VNImageRequestHandler=2)
    monkeypatch.setitem(sys.modules, "Vision", standard)
    bundle = SimpleNamespace(load=lambda: True)
    monkeypatch.setitem(
        sys.modules,
        "Foundation",
        SimpleNamespace(NSBundle=SimpleNamespace(bundleWithPath_=lambda name: bundle)),
    )
    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(lookUpClass=lambda name: 3))
    assert native_vision._text_classes.__wrapped__() == (1, 2)
