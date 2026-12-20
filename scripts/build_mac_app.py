"""Build an ad-hoc signed QuietPhone companion. Does not install or touch a phone."""

import argparse
import platform
import plistlib
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*argv: str | Path) -> None:
    subprocess.run(argv, check=True)


def icon(binary: Path, temp: Path, target: Path) -> None:
    base = temp / "icon.png"
    run(binary, "--icon", base)
    icons = temp / "QuietPhone.iconset"
    icons.mkdir()
    for points in (16, 32, 128, 256, 512):
        for scale, suffix in ((1, ""), (2, "@2x")):
            size = str(points * scale)
            name = icons / f"icon_{points}x{points}{suffix}.png"
            subprocess.run(
                ["/usr/bin/sips", "-z", size, size, base, "--out", name],
                check=True,
                stdout=subprocess.DEVNULL,
            )
    run("/usr/bin/iconutil", "-c", "icns", "-o", target, icons)


def build(output: Path, cli: Path | None) -> None:
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("Build on Apple silicon with the macOS 26 SDK or later.")
    if output.name != "QuietPhone.app" or output.exists() or output.is_symlink():
        raise SystemExit("Choose a new destination ending in QuietPhone.app.")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        temp = Path(scratch)
        app = temp / output.name
        contents = app / "Contents"
        binary = contents / "MacOS/QuietPhone"
        resources = contents / "Resources"
        binary.parent.mkdir(parents=True)
        resources.mkdir()
        info = {
            "CFBundleName": "QuietPhone",
            "CFBundleExecutable": "QuietPhone",
            "CFBundlePackageType": "APPL",
            "CFBundleIconFile": "QuietPhone",
            "CFBundleIdentifier": "dev.inmove.quietphone.mac",
            "CFBundleShortVersionString": version,
            "CFBundleVersion": version,
            "LSMinimumSystemVersion": "26.0",
            "NSHighResolutionCapable": True,
            "NSMicrophoneUsageDescription": "음성 시작을 누른 동안 Mac에서 명령을 인식합니다.",
            "NSSpeechRecognitionUsageDescription": "Mac에서 음성 명령을 텍스트로 변환합니다.",
        }
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        run(
            "/usr/bin/swiftc",
            "-O",
            "-parse-as-library",
            "-D",
            "QUIETPHONE_APP",
            "-target",
            "arm64-apple-macos26.0",
            "-file-prefix-map",
            f"{ROOT}=.",
            ROOT / "src/quietphone/data/Voice.swift",
            *sorted((ROOT / "macos").glob("*.swift")),
            "-o",
            binary,
        )
        icon(binary, temp, resources / "QuietPhone.icns")
        for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
            shutil.copyfile(ROOT / name, resources / name)
        run("/usr/bin/codesign", "--force", "--sign", "-", app)
        run("/usr/bin/codesign", "--verify", "--strict", app)
        run(binary, "--self-test", *([cli.absolute()] if cli else []))
        app.rename(output)
    print(f"Built {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/QuietPhone.app")
    parser.add_argument("--cli", type=Path, help="CLI to use only for the offline preview test")
    args = parser.parse_args()
    build(args.output.absolute(), args.cli)
