# QuietPhone 0.10 performance

[한국어](performance-0.10.ko.md) · [Results as JSON](evidence/2026-12-20/benchmarks-0.10.json) · [Download measurements](https://github.com/deximple/QuietPhone/releases/tag/v0.10.0) · [Next tests](performance-next.md)

**A small clock animation took 33.77 ms to read at the median.** One grouped Phone Harness OCR call on the same generated image took 65.87 ms. When the whole theme changed, Phone Harness led by 30.22 ms. QuietPhone had a slower 95th percentile in both cases.

These tests ran on one Apple silicon Mac with macOS 27.2.1, Python 3.12.13 and PyObjC 13.1. They used generated images, a simulated window and synthetic speech. The [0.9 Home Screen study](performance-0.9.md) is the latest paired real-device evidence. No new iPhone or microphone measurement was taken for 0.10.

## One grouped read per frame

Both readers received the same 800 × 1732 lossless TIFF. The generated page has twelve icons. Before measuring, we fixed eight English labels to find and one absent label. Each reader had to answer all nine checks on each image. One warm-up per reader and case is reported separately in the archive. The next 30 frames per case were timed in alternating order. No two consecutive frames were identical.

| Change | QuietPhone p50 / p95 | Phone Harness p50 / p95 | QuietPhone faster | Median ratio, 95% interval |
|---|---:|---:|---:|---:|
| Clock hand moves | 33.77 / 89.86 ms | 65.87 / 85.03 ms | 27/30 | 1.950× [1.728, 2.358] |
| Clock moves and theme switches | 116.80 / 158.52 ms | 86.58 / 128.57 ms | 1/30 | 0.741× [0.681, 0.809] |

Each reader matched **540/540** expected answers. The reference used one call to the [unmodified Phone Harness OCR module](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py) and matched text from that call. QuietPhone also validated icon geometry and the Home layout. The reference reads a prepared file and QuietPhone receives the same bytes in memory. Drawing, writing the reference file, starting the parent process, window confirmation, capture and phone actions are outside these timers.

QuietPhone used a padded region on 27 clock frames, refreshed the full image on three and read every theme change in full. A changed label cannot become a positive match from a crop. These examples do not establish accuracy on unseen layouts, text changes or warnings. A preliminary run before the icon-edge optimization also appears in the archive. Host load varied across runs.

Ratios divide the reference median by QuietPhone's median. Each interval resamples the 30 pairs together 10,000 times with seed 103. The p95 uses nearest rank. The intervals describe this sequence only. The periodic refreshes and shared host constrain how far these results generalize.

## Returning control

A temporary helper simulates a 750 ms interactive window check. Each pair alternates package order between 0.9.0 and 0.10.0. Twenty pairs per case include helper cleanup and exclude Python startup. The fixture checks that no input was sent, that each started session closed and that only the approved case reached simulated OCR.

| Scenario | 0.9 p50 / p95 | 0.10 p50 / p95 |
|---|---:|---:|
| Approval expired before the request | 836.45 / 930.80 ms | 3.21 / 5.22 ms |
| First observed pointer conflict to return | 770.36 / 801.13 ms | 28.21 / 41.16 ms |
| Approved request, no conflict | 843.78 / 900.93 ms | 846.44 / 926.49 ms |

The expired case launched zero snapshots in 0.10. After this series the snapshot reader was hardened to discard a partial UTF-8 reply before decoding. A three-pair smoke check on that revision retained the stop behavior. When a person takes over, only the current QuietPhone snapshot client can be interrupted. The helper's session start and end still finish. These numbers exclude the time until the first conflict sample. A real helper may finish cleanup at a different speed. **Normal requests showed no speedup in this fixture.**

For an approved Home read, inspect `data.timing.preflight_parts_ms` in `observe --home` or each row of `data.samples_ms` in `benchmark --home`. `initial` includes lock acquisition, initial permission and session checks and dispatch to the worker. `prepare` starts the reader, `window_check` includes the fresh helper check and any session start, and `before_capture` includes the return from the worker and the final guard. Their sum approximates `preflight` within rounding. Capture and recognition have their own timers. No label, title, identifier or image is added to the timing report.

## Text and speech

Twenty-four batches of eight fixed Korean and English phrases rotated across three modes. The sender waited for each JSON response before writing the next phrase. All three matched 192/192 ordered plans. The batch clock starts before launch and includes exit. The reply clock ends when the caller parses the line.

| Final text only | Eight replies p50 / p95 | First reply p50 / p95 |
|---|---:|---:|
| 0.9, separate commands | 415.45 / 477.09 ms | 43.44 / 52.33 ms |
| 0.10, separate commands | 260.84 / 325.89 ms | 28.61 / 33.43 ms |
| 0.10, `voice --stream` | 33.79 / 48.34 ms | 28.79 / 37.32 ms |

The **12.3×** batch improvement over 0.9 applies to finalized text on a local pipe. It includes avoiding repeated startup. A stream previews only. After timing, the reader was updated to handle a split CRLF terminator at the byte limit and close a broken output pipe once. The [voice guide](voice.md) explains the new microphone timing fields.

The same 34 generated audio examples used in 0.9 yielded 32 exact plans or intended refusals. File preview took 230.43 / 400.66 ms p50 / p95 including launch, with the Swift helper already compiled. The Notes request was missed. A two-app phrase returned only Calculator with low confidence. Both cases remained previews. No unexpected open plan occurred. Reusing the earlier examples limits generalization. We have no comparable Skydive or live microphone result.

## Smaller costs

- Repacking scanlines one band at a time reduced median tile-index time by 20–34% over four dimensions. All 240 paired outputs matched the 0.9 implementation byte for byte. The 800 × 1732 case went from 3.434 to 2.550 ms.
- A straight edge needs at least 13 of 17 samples above the contrast threshold. The fifth weak sample proves the candidate cannot pass. An additional local check found identical decisions at 10,000 generated positions. A candidate can only fail early.
- On one cold start, `doctor --ocr`'s generated-text diagnostic took 13.75 seconds on its first recognition and 52 ms on its repeat. Run it before a first benchmark. Live reads still have an eight-second OCR deadline.

## Reproduce

Download `quietphone-0.10.0-benchmarks.zip` and `SHA256SUMS.txt` from the [alpha release](https://github.com/deximple/QuietPhone/releases/tag/v0.10.0). Check the archive digest and run `python3 verify.py` inside the extracted directory. The verifier recomputes summaries from numeric rows. It needs no Mac or phone.

To repeat the timings, use the 0.10.0 source tree on macOS. Set `BASE` to the directory containing an extracted 0.9.0 `quietphone/` package and `PH_OCR` to the pinned file above. The grouped test verifies its digest before loading it. Use the local Yuna and Samantha voices and ffmpeg for the optional file test.

```sh
uv sync --locked --all-groups --python 3.12
uv run --locked python scripts/benchmark_grouped.py --reference "$PH_OCR" --samples 30
uv run --locked python scripts/benchmark_handoff.py --baseline "$BASE" --samples 20
uv run --locked python scripts/benchmark_voice_stream.py --baseline "$BASE" --samples 24
uv run --locked python scripts/benchmark_tiles.py --samples 60
uv run --locked python scripts/benchmark_voice.py
```
