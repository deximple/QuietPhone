"""Write a local synthetic QA file with a fresh run id.

Does not open a socket, start a server, or copy the file to a phone.
"""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests" / "fixtures" / "synthetic_qa.html"
DEST_DIR = ROOT / "tests" / "fixtures" / "runs"


def main() -> None:
    run_id = "QP-RUN-" + secrets.token_hex(4).upper()
    html = SOURCE.read_text(encoding="utf-8")
    baked = html.replace(
        '<meta name="quietphone-run" content="">',
        f'<meta name="quietphone-run" content="{run_id}">',
        1,
    )
    if run_id not in baked:
        raise SystemExit("fixture template has no run-id slot")
    DEST_DIR.mkdir(parents=True, exist_ok=True)
    dest = DEST_DIR / f"{run_id}.html"
    dest.write_text(baked, encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    main()
