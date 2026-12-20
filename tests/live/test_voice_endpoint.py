"""Test the shipped Swift silence detector on generated blocks. No microphone APIs."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        sys.platform != "darwin" or os.environ.get("QUIETPHONE_LIVE_READONLY") != "1",
        reason="Opt-in Swift check",
    ),
]


def test_synthetic_endpoint_reset_limit_and_timing(tmp_path):
    voice = Path(__file__).resolve().parents[2] / "src/quietphone/data/Voice.swift"
    text = voice.read_text()
    definitions = text[text.index("enum SpeechFailure") : text.index("private func now")]
    detector = text[text.index("private struct Endpoint") : text.index("private func listen")]
    assert "AVAudio" not in definitions + detector and "AVCaptureDevice" not in definitions + detector
    probe = tmp_path / "main.swift"
    probe.write_text(
        definitions
        + detector
        + r"""
func check() throws {
    let loud = [Int16](repeating: 4096, count: 320)
    let quiet = [Int16](repeating: 0, count: 320)
    var endpoint = Endpoint()
    for i in 0..<47 {
        let active = i < 7 || i == 26
        let complete = try endpoint.complete(active ? loud : quiet, received: Double(i) * 20)
        precondition(complete == (i == 46))
    }
    let times = try endpoint.timing(at: 978)
    precondition(times["audio_ms"] == 940)
    precondition(times["silence_ms"] == 400)
    precondition(times["tail_ms"] == 458)
    // After a 900 ms phrase, leave a 320 ms gap before another word.
    // A shorter 260 ms rule would clip a late cancellation in this example.
    var late = Endpoint()
    var earlyCut: Int?
    for i in 0..<96 {
        let active = i < 45 || (61..<76).contains(i)
        let complete = try late.complete(active ? loud : quiet, received: Double(i) * 20)
        if earlyCut == nil && late.heard >= rate / 2 && late.silent >= rate * 26 / 100 {
            earlyCut = i
        }
        precondition(complete == (i == 95))
    }
    precondition(earlyCut == 57)
    var empty = Endpoint()
    for i in 0..<400 {
        let done = try empty.complete(quiet, received: Double(i) * 20)
        precondition(!done)
    }
    do {
        _ = try empty.complete(loud, received: 8020)
        preconditionFailure("overlong signal accepted")
    } catch SpeechFailure.noPhrase {}
}
try check()
"""
    )
    subprocess.run(
        ["/usr/bin/swift", str(probe)], stdin=subprocess.DEVNULL, check=True, timeout=60
    )
