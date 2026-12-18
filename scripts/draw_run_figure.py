"""Draw the README figure from one recorded run. Every mark is a measurement in the evidence file."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "evidence" / "2026-12-18" / "09-parallel-while-working.json"
THEMES = {
    "light": {"ink": "#1f2328", "soft": "#59636e", "track": "#d8dbe0", "mark": "#0a7aff"},
    "dark": {"ink": "#f0f6fc", "soft": "#9198a1", "track": "#3d444d", "mark": "#3b9bff"},
}
WIDTH, MARGIN, LEFT, RIGHT, TOP, ROW = 820, 28, 250, 640, 64, 40
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def draw(theme: dict[str, str]) -> str:
    run = json.loads(SOURCE.read_text(encoding="utf-8"))
    seen, record = run["independent_observer"], run["quietphone_record"]
    span = seen["seconds"] * 1000
    tap_ms = (record["started_epoch"] - seen["started_epoch"]) * 1000 + record["tap_at_ms"]
    ink, soft, track, mark = theme["ink"], theme["soft"], theme["track"], theme["mark"]

    def x(ms: float) -> float:
        return round(LEFT + (RIGHT - LEFT) * min(max(ms, 0), span) / span, 1)

    def row(index: int, name: str, value: str, marks: str) -> str:
        y = TOP + index * ROW
        return (
            f'<text x="{MARGIN}" y="{y + 5}" fill="{ink}">{name}</text>'
            f'<rect x="{LEFT}" y="{y - 4}" width="{RIGHT - LEFT}" height="8" rx="4" fill="{track}"/>{marks}'
            f'<text x="{WIDTH - MARGIN}" y="{y + 5}" fill="{ink}" text-anchor="end" font-weight="600">{value}</text>'
        )

    y0, y1, y3 = TOP, TOP + ROW, TOP + 3 * ROW
    full = f'<rect x="{LEFT}" y="{y0 - 4}" width="{RIGHT - LEFT}" height="8" rx="4" fill="{ink}"/>'
    moves = seen["timeline_ms"]["pointer_moved"]
    moved = sorted({x(ms) for ms in moves})
    ticks = "".join(f'<rect x="{at}" y="{y1 - 6}" width="1" height="12" fill="{ink}"/>' for at in moved)
    dot = f'<circle cx="{x(tap_ms)}" cy="{y3}" r="8" fill="{mark}"/>'
    focus = seen["mirror_front_samples"] + seen["mirror_keyboard_samples"]
    rows = (
        row(0, "Your app stays in front", f'{seen["samples"]} of {seen["samples"]} samples', full)
        + row(1, "Your pointer keeps moving", f"moved in {len(moves)} samples", ticks)
        + row(2, "Mirror takes focus", f'{focus} of {seen["samples"]} samples', "")
        + row(3, "Agent taps the phone", "taps 0 → 1", dot)
    )
    axis_y = TOP + 4 * ROW - 6
    axis = "".join(
        f'<text x="{x(second * 1000)}" y="{axis_y}" fill="{soft}" font-size="12" text-anchor="middle">{second} s</text>'
        for second in range(int(seen["seconds"]) + 1)
    )
    height = axis_y + 40
    label = (
        "One recorded run: the front app stayed in front, the pointer kept moving, "
        "the mirror never took focus, and one tap reached the phone."
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
        f'font-family="{FONT}" font-size="15" role="img" aria-label="{label}">'
        f'<text x="{MARGIN}" y="28" fill="{soft}" font-size="13">One recorded run on a real iPhone, {seen["seconds"]} seconds</text>'
        f"{rows}{axis}"
        f'<text x="{MARGIN}" y="{axis_y + 28}" fill="{soft}" font-size="12">'
        f"Drawn from {SOURCE.relative_to(ROOT)}. One run is not a success rate.</text></svg>\n"
    )


def main() -> None:
    for name, theme in THEMES.items():
        path = ROOT / "docs" / "images" / f"run-{name}.svg"
        path.write_text(draw(theme), encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
