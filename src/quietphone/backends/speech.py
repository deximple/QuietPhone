"""Bounded on-device dictation. The helper receives PCM bytes or a one-shot listen flag."""

import hashlib
import io
import json
import math
import os
import platform
import stat
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns

from quietphone import errors

MAX_WAV_BYTES = 1024 * 1024
SAMPLE_RATE = 16_000
MAX_FRAMES = 8 * SAMPLE_RATE
PLIST = b"""<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>dev.inmove.quietphone.Voice</string>
<key>CFBundleName</key><string>QuietPhone Voice</string>
<key>NSMicrophoneUsageDescription</key><string>Listen for one QuietPhone command on this Mac.</string>
</dict></plist>"""


class SpeechError(Exception):
    def __init__(self, message: str, code: str = errors.HOST_FAILURE) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass(frozen=True)
class Transcript:
    phrase: str
    alternative: str
    confidence: float
    timing: dict[str, float]


def _ensure_private(folder: Path) -> None:
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise SpeechError("The voice cache must be a private directory owned by this user.")


def _binary() -> Path:
    if sys.platform != "darwin" or int(platform.mac_ver()[0].split(".")[0]) < 26:
        raise SpeechError(
            "Speech input needs macOS 26 or later. Text input works with --stdin.",
            errors.UNSUPPORTED_OS,
        )
    source = Path(__file__).resolve().parents[1] / "data" / "Voice.swift"
    data = source.read_bytes()
    key = hashlib.sha256(data + PLIST + platform.machine().encode()).hexdigest()
    base = Path.home() / "Library" / "Caches" / "QuietPhoneVoice"
    _ensure_private(base)
    target = base / f"voice-{key}"
    if target.exists() or target.is_symlink():
        info = target.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o500
        ):
            raise SpeechError("The cached speech helper could not be verified.")
        return target
    if subprocess.run(
        ["/usr/bin/xcode-select", "-p"],
        timeout=5,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode:
        raise SpeechError("Local speech input needs the Swift compiler and a macOS 26 SDK.")
    with tempfile.TemporaryDirectory(dir=base) as temp:
        folder = Path(temp)
        plist = folder / "Voice.plist"
        plist.write_bytes(PLIST)
        swift = folder / "Voice.swift"
        swift.write_bytes(data)
        binary = folder / "voice"
        ld = [
            item
            for arg in ("-sectcreate", "__TEXT", "__info_plist", str(plist))
            for item in ("-Xlinker", arg)
        ]
        command = ["/usr/bin/swiftc", "-O", "-parse-as-library", str(swift), *ld, "-o", str(binary)]
        if subprocess.run(
            command,
            timeout=90,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode:
            raise SpeechError("The voice helper needs the Swift compiler and a macOS 26 SDK.")
        binary.chmod(0o500)
        os.replace(binary, target)
    return target


def _pcm(path: str) -> bytes:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 44 <= info.st_size <= MAX_WAV_BYTES:
                raise ValueError
            raw = f.read(MAX_WAV_BYTES + 1)
            if len(raw) != info.st_size:
                raise ValueError
        with wave.open(io.BytesIO(raw), "rb") as wav:
            n = wav.getnframes()
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (
                1,
                2,
                SAMPLE_RATE,
                "NONE",
            ) or not 1 <= n <= MAX_FRAMES:
                raise ValueError
            pcm = wav.readframes(n)
            if len(pcm) != n * 2:
                raise ValueError
            return pcm
    except (OSError, ValueError, EOFError, wave.Error):
        raise SpeechError(
            "Use a local 16 kHz mono PCM16 WAV of at most eight seconds.", errors.USAGE
        ) from None


def _decode(payload: bytes, check: bool) -> Transcript:
    if len(payload) > 4096:
        raise ValueError
    fields = json.loads(payload)
    if not isinstance(fields, dict):
        raise ValueError
    if check:
        if fields.get("ready") is not True:
            raise ValueError
        return Transcript("", "", 0, {})

    def number(key: str, maximum: float) -> float:
        value = fields[key]
        if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= maximum:
            raise ValueError
        return float(value)

    def text(key: str) -> str:
        phrase = fields[key]
        if not isinstance(phrase, str) or len(phrase.encode("utf-8")) > 256:
            raise ValueError
        return phrase

    timing = {key: number(key + "_ms", 60000) for key in ("prepare", "finish", "repair")}
    if fields.keys() & {"audio_ms", "silence_ms", "tail_ms"}:
        timing["audio"] = number("audio_ms", 8000)
        timing["silence"] = number("silence_ms", timing["audio"])
        timing["tail"] = number("tail_ms", 60000)
        if timing["silence"] < 400 or timing["audio"] - timing["silence"] < 125:
            raise ValueError
    return Transcript(text("phrase"), text("alternative"), number("confidence", 1), timing)


def transcribe(
    language: str, *, audio: str | None, check: bool, listen: bool, preview: bool = True
) -> Transcript:
    if language not in ("ko", "en") or sum([audio is not None, check, listen]) != 1:
        raise SpeechError("Choose one speech source and language.", errors.USAGE)
    try:
        pcm = _pcm(audio) if audio is not None else b""
        helper = _binary()
        mode = "check" if check else "listen" if listen else "file"
        options = [str(helper), mode, language]
        if preview and not check:
            options.append("preview")
        start = perf_counter_ns()
        proc = subprocess.run(
            options,
            input=pcm,
            stdout=subprocess.PIPE,
            stderr=None if listen else subprocess.DEVNULL,
            timeout=32 if listen else 15,
        )
        if proc.returncode == 20:
            raise SpeechError(
                "Install the requested on-device dictation language on the Mac first."
            )
        if proc.returncode == 21:
            raise SpeechError("Microphone permission was not granted.", errors.PERMISSION_REQUIRED)
        if proc.returncode == 22:
            raise SpeechError(
                "No complete phrase was heard. Nothing was sent.", errors.UNSUPPORTED_ACTION
            )
        if proc.returncode:
            raise SpeechError("On-device speech recognition did not finish.")
        result = _decode(proc.stdout, check)
        result.timing["helper"] = round((perf_counter_ns() - start) / 1e6, 3)
        return result
    except KeyboardInterrupt:
        raise SpeechError("Voice input interrupted. No command was executed.") from None
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        OverflowError,
        RecursionError,
        EOFError,
    ):
        raise SpeechError("The local speech helper did not return a valid result.") from None
