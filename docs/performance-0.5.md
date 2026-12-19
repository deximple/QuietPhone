# QuietPhone 0.5.0 measurements

See [0.6.0 measurements](performance-0.6.md) for repeated questions, Korean caption recovery and the updated comparison.

A grouped wait checked four labels in **one reading**. Four individual waits needed four. Median time in a warm synthetic test was **84.96 ms** for the group and **335.14 ms** for the four commands. For a screen already showing all four labels, the existing batch `find --exact` was equally fast. Use `wait --all` when the labels may appear later.

These results cover a single Mac and three separate experiments. None times a complete phone task. No phone input, screen capture, session approval or focus change was used. The device preflight in strict mode returned `HUMAN_ACTIVE`. Phone-side effects and latency remain unmeasured for 0.5.

## Four labels in one frame

| In-process command on generated lists | Reads | Warm p50 | Warm p95 |
| --- | ---: | ---: | ---: |
| Four `wait --text … --exact` calls | 4 | 335.14 ms | 391.43 ms |
| One `find … --exact` | 1 | 85.44 ms | 102.59 ms |
| One `wait --all …` | 1 | 84.96 ms | 103.37 ms |

Thirty warm samples per case used real Vision with fabricated host checks, files and a simulated clock. Command order rotated. All labels were already present. This measures the in-process CLI through its result, excluding Python startup and device latency. No test failed. The first operation in the process was always the four-call case. It took 15.12 s in the final run and 0.79 s in a pilot. This large variation deserves a separate cold-start test. First samples are retained in the kit and excluded from warm percentiles for every case. The earlier pilot gave warm medians of 471, 114 and 113 ms respectively.

Two additional simulations used a fake event sink and synthetic token streams. An app lookup took eight readings and a search with three verified scrolls took ten. All 31 attempts per workflow passed. The comparison makes no claim about their elapsed time on hardware.

## Mac readiness and window discovery

The v0.4.0 and v0.5.0 adapters ran in alternating order for 60 pairs after two warmups. Every pair agreed on the readiness checks, chosen window and current-Space result. The combined median fell **54.4%**. That measurement includes a single readiness pass, listing, process check, selection and Space lookup. Full actions have more steps, including agent-desktop confirmation and focus checks.

| Host stage | 0.4.0 p50 / p95 (ms) | 0.5.0 p50 / p95 (ms) |
| --- | ---: | ---: |
| Readiness | 45.20 / 51.47 | 16.36 / 20.97 |
| Window list | 9.12 / 16.27 | 6.74 / 14.27 |
| Current Space | 5.55 / 7.96 | 4.61 / 7.09 |
| Combined | 61.05 / 67.27 | 27.85 / 34.01 |

The main gain came from eliminating duplicate permission calls within each pass. Space lookup alone varied. In a separate unpaired series it rose from 3.94 to 4.90 ms. No cross-action permission or window cache was used.

## Direct reader comparison with Phone Harness

Each trial read three files. The first lacked the target, the second had identical bytes, and the third contained the target. All four readers saw the same 72 starting images twice with rotating order. The timer includes label matching. It excludes capture, helper startup, process launch, sleeps, and iOS.

| Reader | First p50 | Repeat p50 | Changed p50 | Total p50 / p95 | Correct transitions | Exact labels |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Phone Harness at 8f1e0ff](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py), host default | 83.10 | 80.23 | 82.39 | 246.53 / 312.90 | 72/144 | 288/576 |
| Same reader with Korean and English | 90.89 | 94.89 | 94.05 | 281.58 / 371.52 | 138/144 | 537/576 |
| Diagnostic with both languages, automatic detection and identical-file reuse | 85.84 | 0.104 | 84.92 | 170.95 / 236.80 | 144/144 | 575/576 |
| QuietPhone 0.5.0 wait | 87.53 | 0.155 | 87.07 | 172.63 / 232.75 | 144/144 | 575/576 |

Times are milliseconds. Total percentiles use the sum within each trial. No reader reported a target early. The default language on this host was English. Both modified readers are local controls. The final diagnostic adds a file digest and a copy of the previous recognition result. QuietPhone checks uniqueness, confidence and blocking screen cues. Confidence floors were 0.5 for QuietPhone and 0.3 for Phone Harness.

QuietPhone used 30.0% less median time than the stock reader and 38.7% less than the bilingual reader on this workload. The diagnostic was 1.0% faster than QuietPhone at the median. The two swapped places between rounds. On the 72 transitions all four got right, medians were 249.01, 284.86, 169.01 and 168.41 ms respectively. A fresh first read was slower in QuietPhone than in the default reader. File reuse requires identical bytes. Changes to the clock, cursor or PNG metadata may remove the gain entirely. **No 100× overall result has been shown.**

### Captions and icon locations

The corpus has 48 lists and 24 grids. Exact-label scores count each image once, with a position tolerance. Both automatic readers missed the Korean caption 건강 on a light 480-point grid at 3×. That caption was not the destination in the transition test. A separate untimed QuietPhone `find` checked icon locations. Its median distance from the synthetic center was 0.45 points across 287 detected icons. The matching diagnostic using the [fixed vertical offset](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/helpers.py) had a median error of 9.11 points. Both landed inside 287 squares in this geometry calculation. No taps were sent.

A separate comparison used 72 paired fresh grid reads per version. Skipping icon geometry for text-only waits preserved text, confidence and label positions in all pairs. The median fell from 128.63 to 112.42 ms. The p95 rose from 184.82 to 192.26 ms. The next round should examine this variation separately from list performance.

## Reproduction

Download the [0.5 benchmark kit](https://github.com/deximple/QuietPhone/releases/download/v0.5.0/quietphone-0.5.0-benchmarks.zip) for raw observations, pinned reader checks and rerun instructions. This Mac used macOS 27.2.1 arm64, Python 3.12.13 and PyObjC Vision 13.1. The checkout also includes a standalone simulator.

```sh
uv sync --locked
PYTHONPATH=. uv run --locked python scripts/benchmark_observation.py --samples 30
PYTHONPATH=. uv run --locked python scripts/benchmark_observation.py --samples 30 --host
```

The optional host mode queries real Mac metadata and permissions only. To interpret a real observation, inspect `data.elapsed_ms`, `data.readings`, `data.ocr_reused` and `data.timing_ms`. See the [0.6 experiments and stop conditions](https://github.com/deximple/QuietPhone/blob/v0.5.0/docs/performance-next.md) and [0.4 baseline](performance.md).
