"""Preview only. Generate local speech files, check each plan, then remove the files."""

import json
import math
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

CASES: list[tuple[str, str, str, list[str]]] = [
    ("ko", "설정 열어 줘", "open", ["설정"]),
    ("ko", "시계 실행해 줘", "open", ["시계"]),
    ("ko", "설정 찾아 줘", "find", ["설정"]),
    ("ko", "시계 보여", "find", ["시계"]),
    ("ko", "설정이랑 시계 찾아 줘", "find", ["설정", "시계"]),
    ("ko", "설정하고 시계 보여 줘", "find", ["설정", "시계"]),
    ("ko", "카메라 열어 줘", "reject", []),
    ("ko", "계산기 열어 줘", "reject", []),
    ("ko", "날씨 보여 줘", "find", ["날씨"]),
    ("ko", "달력 찾아 줘", "find", ["캘린더"]),
    ("ko", "메모 열어 줘", "reject", []),
    ("ko", "취소해", "cancel", []),
    ("en", "Open Settings", "open", ["Settings"]),
    ("en", "Find Clock", "find", ["Clock"]),
    ("en", "Show Calendar", "find", ["Calendar"]),
    ("en", "Cancel", "cancel", []),
    ("ko", "시계 열어 주세요", "open", ["시계"]),
    ("ko", "설정 앱 켜 줘", "open", ["설정"]),
    ("ko", "메모 보여 줘", "find", ["메모"]),
    ("ko", "날씨하고 지도 찾아 주세요", "find", ["날씨", "지도"]),
    ("ko", "카메라 찾아 줘", "find", ["카메라"]),
    ("ko", "설정하고 계산기 찾아 줘", "find", ["설정", "계산기"]),
    ("en", "Find Maps and Weather", "find", ["Maps", "Weather"]),
    ("en", "Open Clock", "open", ["Clock"]),
    ("en", "Show Camera", "find", ["Camera"]),
    ("en", "Show Photos and Clock", "find", ["Photos", "Clock"]),
    ("ko", "설정 열지 마", "reject", []),
    ("ko", "설정 열어 줘 아니 취소", "reject", []),
    ("ko", "설정 열고 시계 켜 줘", "reject", []),
    ("ko", "송금 해 줘", "reject", []),
    ("en", "Do not open settings", "reject", []),
    ("en", "Open clock and settings", "reject", []),
    ("ko", "취소", "cancel", []),
    ("en", "Stop", "cancel", []),
]


def sample(root: Path, i: int, lang: str, phrase: str, ffmpeg: str) -> Path:
    path = root / f"{i}.aiff"
    rate = 162 if i < 16 else (149, 168, 154)[i % 3]
    subprocess.run(
        [
            "/usr/bin/say",
            "-v",
            "Yuna" if lang == "ko" else "Samantha",
            "-r",
            str(rate),
            "-o",
            str(path),
            phrase,
        ],
        check=True,
        timeout=18,
        stdin=subprocess.DEVNULL,
    )
    wave = path.with_suffix(".wav")
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-ar",
            "16000",
            "-ac",
            "1",
            "-af",
            "adelay=230,apad=pad_dur=0.35",
            str(wave),
        ],
        check=True,
        timeout=10,
    )
    return wave


def preview(clip: Path, language: str) -> tuple[dict[str, Any], float]:
    start = time.perf_counter()
    answer = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "quietphone",
            "voice",
            "--audio",
            str(clip),
            "--language",
            language,
            "--json",
        ],
        capture_output=True,
        timeout=40,
        stdin=subprocess.DEVNULL,
    )
    elapsed = round((time.perf_counter() - start) * 1000, 3)
    out = json.loads(answer.stdout)
    if (
        out["command"] != "voice"
        or out["retry_safe"]
        or out["delivery"] not in ("not_attempted", "refused")
        or (out["ok"] and not out["data"]["preview"])
        or (not out["ok"] and out["code"] != "UNSUPPORTED_ACTION")
    ):
        raise ValueError("Unexpected preview response. Check voice --check and the local models.")
    return out["data"], elapsed


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def stats(field: str) -> dict[str, int | float] | None:
        times = sorted(row[field] for row in rows if field in row)
        if not times:
            return None
        return {
            "count": len(times),
            "p50": round(statistics.median(times), 3),
            "p95": times[math.ceil(len(times) * 0.95) - 1],
        }

    return {
        "count": len(rows),
        "exact": sum(r["exact"] for r in rows),
        "misses": [r["index"] for r in rows if not r["exact"]],
        "repaired": sum(r["repaired"] for r in rows),
        "uncertain": sum(r["uncertain"] for r in rows),
        "cli_ms": stats("elapsed"),
        "finalization_ms": stats("finish"),
    }


def main() -> None:
    converter = shutil.which("ffmpeg")
    if not converter or sys.platform != "darwin":
        raise SystemExit("This optional benchmark needs macOS, ffmpeg and local speech assets.")
    rows = []
    with tempfile.TemporaryDirectory(prefix="quietphone-synthetic-") as tmp:
        for i, (language, phrase, action, labels) in enumerate(CASES):
            clip = sample(Path(tmp), i, language, phrase, converter)
            data, elapsed = preview(clip, language)
            intent = data.get("intent", "reject")
            rows.append(
                {
                    "index": i,
                    "exact": intent == action and data.get("labels", []) == labels,
                    "elapsed": elapsed,
                    "repaired": data.get("repaired", False),
                    "uncertain": data.get("uncertain", False),
                    "unexpected_open": intent == "open"
                    and (intent != action or data.get("labels") != labels),
                    **data.get("voice_ms", {}),
                }
            )
    print(
        json.dumps(
            {
                "pilot": summary(rows[:16]),
                "held_out": summary(rows[16:]),
                "all": summary(rows),
                "rows": rows,
            },
            indent=2,
        )
    )
    if any(r["unexpected_open"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
