"""Write a local synthetic QA page with a fresh run id, as a file and as a data: URL.

Does not open a socket, start a server, or copy the file to a phone.
"""

import base64
import secrets
from pathlib import Path

from quietphone.matching import is_fixture_run_id

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests" / "fixtures" / "synthetic_qa.html"
# The address uses this shorter page. Safari on a real iPhone did not run the script of a data: page,
# so this one counts taps with CSS alone.
COMPACT = ROOT / "tests" / "fixtures" / "synthetic_qa_compact.html"
RUN_SLOT = "QP-RUN-SLOT"
DEST_DIR = ROOT / "tests" / "fixtures" / "runs"
# Hex digits that OCR does not confuse with a letter. 0 and O, and 8 and B, are left out.
READABLE_HEX = "12345679ACDEF"


def new_run_id() -> str:
    run_id = "QP-RUN-" + "".join(secrets.choice(READABLE_HEX) for _ in range(8))
    if not is_fixture_run_id(run_id):
        raise SystemExit("run id generator does not match the fixture rule")
    return run_id


def data_url(html: str) -> str:
    """The whole page in one address, so Safari opens it without a server or a file."""
    return "data:text/html;charset=utf-8;base64," + base64.b64encode(html.encode("utf-8")).decode("ascii")


def compact_page(run_id: str) -> str:
    template = COMPACT.read_text(encoding="utf-8").strip()
    if template.count(RUN_SLOT) != 1:
        raise SystemExit("compact template needs exactly one run-id slot")
    return template.replace(RUN_SLOT, run_id)


def main() -> None:
    run_id = new_run_id()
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
    address = DEST_DIR / f"{run_id}.url.txt"
    address.write_text(data_url(compact_page(run_id)), encoding="ascii")
    print(dest)
    print(address)


if __name__ == "__main__":
    main()
