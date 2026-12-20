# Live opens in 0.13.1

[한국어](performance-0.13.1.ko.md) · [Using the app](live.md) · [Earlier measurements](performance-0.13.md) · [Next experiments](performance-next.md)

One live open still needs two fresh Home Screen readings, one press and two independent positive destination readings. A new reader takes a full image of the approved window directly into memory. It never falls back to a desktop capture. The measurements below use generated data on one Apple silicon Mac running macOS 27.2.1. They exclude speech, iPhone animation, input and user content.

## One fresh target reading

The Swift fixture displays a generated 400 × 866 point window behind the desktop. Its three source raster sizes are drawn into the same window. They do not represent three Macs or display scales. Each size has light and dark appearances. Each reader took one excluded warm-up per appearance and eight timed readings in alternating order. The helper verifies the fixture process and window before and after each read. Both Clock and 설정 must resolve uniquely to the correct icon centres within two points.

| Reader | Correct | Median | p95 | Median capture | Median recognition |
|---|---:|---:|---:|---:|---:|
| Previous file reader | 40/48 | 199.043 ms | 256.545 ms | 135.5 ms | 65.5 ms |
| Live memory reader | 48/48 | 159.633 ms | 186.037 ms | 29.5 ms | 126.5 ms |

Timings use only the 40 pairs with correct answers on both sides. The live reader was faster in all 40. Its median fell 19.8%. The old reader missed eight repetitions of a single light appearance. A failed case remains a failure in the [raw generated results](evidence/2026-12-21/live-frames.json). Repeated readings of these six fixed scenes cannot estimate accuracy on arbitrary screens. p95 uses the nearest rank.

At small 1× sizes the live reader doubles the whole image before recognition, keeping coordinates in points. Fixed Korean and English recognition avoids a missed short Korean warning seen with automatic language detection. This costs recognition time. The original resolution and color profile are retained at larger sizes. In a separate [generated check](../scripts/check_live_frames.py), 40 warnings were blocked, four duplicate captions were detected and four valid grids were resolved. Other text entry and keyboard language settings are unchanged.

## Fresh caption comparison with Phone Harness

A separate run used the [Phone Harness capture function](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/background.py#L130-L161) and [OCR module](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py). Both sources are pinned by digest. The benchmark provides the same synthetic window ID to both methods. Only the reference's first native capture is permitted. Its fallback and window discovery are disabled. No phone driver or event path is loaded.

| Reader | Correct Clock caption | Median | p95 |
|---|---:|---:|---:|
| Phone Harness | 40/48 | 66.048 ms | 81.248 ms |
| QuietPhone live | 48/48 | 139.403 ms | 151.862 ms |

Phone Harness was faster on the 40 mutually correct readings. The common answer is a single confident English caption at the right location. QuietPhone also resolved the icon itself in 48/48 readings and performed its usual full-frame safety checks. The eight caption misses all repeat the same light scene. This [comparison](evidence/2026-12-21/live-reference.json) cannot establish relative voice-to-phone speed.

## Timing and safeguards

During a pinned parallel live open, the existing conflict watcher can count up to three completed 25 ms intervals sampled after the first full capture while OCR is running. A fresh guard interval always follows. A late, absent or irregular series loses credit. Focus, pointer, Space and window checks still veto a press. The second pre-press image, target geometry, helper snapshot and both positive readings remain fresh. Strict mode retains the full wait. The maximum overlap is 75 ms. It cannot be added to a median from a different experiment.

A Clock page can repeat its active title above the four bottom tabs. The live reader requires a complete, confident, ordered tab bar with stable positions and the same unique labels in consecutive readings. A single matching title above the row is allowed. Only labels unique in both readings can anchor a return. Ambiguous input targets and generic tap expectations retain their earlier refusal rules.

## Reproduce on macOS

Run from a trusted checkout. The two window benchmarks require Screen Recording permission for the host. Both report all samples and exit nonzero on any missed answer, including a baseline miss. Run all three sizes separately. The last command expects the pinned Phone Harness checkout at revision `8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0`.

```sh
uv run --locked python scripts/check_live_frames.py
uv run --locked python scripts/benchmark_live_frames.py --source-scale 1 --pairs 8
uv run --locked python scripts/benchmark_live_frames.py --source-scale 2 --pairs 8
uv run --locked python scripts/benchmark_live_frames.py --source-scale 3 --pairs 8
uv run --locked python scripts/benchmark_live_reference.py ../phone-harness/src/phone_harness --pairs 8
```
