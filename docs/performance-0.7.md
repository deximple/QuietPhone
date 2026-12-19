# QuietPhone 0.7 measurements

The first priority was to keep a slow native text request from blocking the agent or masking a visit to the mirror. With a simulated 750 ms window check, 0.7 returned its first answer **11.6% sooner** than 0.6. With neither a helper nor a capture delay, it took **9.1% longer**. Both measurements include starting and closing the process. Neither meets the planned 20% reduction.

All comparative runs below used generated pictures on one arm64 Mac, macOS 27.2.1, Python 3.12.13 and PyObjC Vision 13.1. They exclude phone input, iOS transitions and actual window capture. A live strict-mode candidate check stopped at `HUMAN_ACTIVE`. No complete paired device series is available.

The timed 0.7 reader corresponds to candidate `2f0c16b`. Two subsequent fixes distinguish normal observation expiry from worker failure and skip offscreen room detail requests. Neither condition occurred in the timed comparisons.

## First answer and focus checks

Each pair launched a fresh process for each version in alternating order. The command found two known labels on the same picture. A grid also had to resolve an icon. Four generated images varied list or grid, appearance and scale. Both arms imported the same native host frameworks when the simulated platform first needed them. The actual host, screen capture and event sink were simulated. Each case required a new window check, one correct reading, ordinary activity outside the mirror and zero submitted events.

| Scenario, 30 pairs each | Version | Start through exit p50 / p95 | Reading p50 / p95 | Longest gap per run p50 / p95 |
| --- | --- | ---: | ---: | ---: |
| 750 ms window check | 0.6 | 1,399 / 1,565 ms | 380 / 506 ms | 93 / 148 ms |
| 750 ms window check | 0.7 | 1,238 / 1,342 ms | 202 / 244 ms | 30 / 33 ms |
| Helper absent, no capture delay | 0.6 | 677 / 860 ms | 396 / 506 ms | 93 / 139 ms |
| Helper absent, no capture delay | 0.7 | 739 / 883 ms | 422 / 517 ms | 30 / 31 ms |

The reading interval includes file access, any outstanding worker startup, recognition, optional icon geometry and local exchange. Startup of the child can overlap other work. The wall clock includes the Python test harness. For the last column, the test recorded the largest interval between consecutive simulated focus callbacks in each run and summarized those 30 maxima. It does not measure WindowServer response time or guarantee detection of every brief focus change.

0.7 finished first in 30/30 pairs with the simulated helper and 11/30 without it. In the first scenario the median reading interval fell 47.0%. All calls still waited for the helper check before looking at the picture. In the second scenario the separate Python process added startup cost. An earlier prototype started it late with the host frameworks already loaded in both arms. That series took 640 / 852 ms for 0.6 / 0.7 without the helper and 1,547 / 1,337 ms with it. The final test loads frameworks at the equivalent host check and overlaps a helper-free child import with the parent's imports. The two series use different import schedules. Compare versions within each series.

## What happens on a stall

One live 0.6 read encountered a long Apple Vision call. Sampling showed the system compiling a recognition model inside that call. The observation cannot estimate how often this happens. 0.7 gives a live frame and its detail reads a shared eight-second deadline for worker I/O. A shorter remaining wait or effect budget wins. The parent deletes the temporary file before handing the bytes to the worker. It can interrupt a blocked exchange on a detected parallel conflict and close the child on failure. A timeout cannot establish absence, delivery or a verified effect.

Use `quietphone doctor --ocr` for a first-use check on generated English and Korean text. The three reads allow a combined 90 seconds for model initialization. Diagnostic times describe this small sample. A subsequent command starts its own process. See [diagnosis](troubleshooting.md#slow-first-read) and [privacy](privacy.md).

## Mixed-script regression set

| Version | Exact words | Korean | Hits in empty cells | Supplementary errors | Read p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.6 | 1,030/1,032 | 64/64 | 0/24 | 0/7 | 99.58 / 182.26 ms |
| 0.7 | 1,030/1,032 | 64/64 | 0/24 | 0/7 | 100.09 / 167.23 ms |

Both adapters saw each of the 88 images from the [0.6 study](performance-0.6.md) once. The earlier adapter used the same supporting code. The current adapter used its isolated worker. Seven Korean labels were recovered in each version. All seven stayed read-only. The two known English errors remain on reduced-contrast lists. These are regression cases already seen in 0.6.

In a separate diagnostic we used the known test position for eight variations of one cell. The full-frame reader returned `lasks` with confidence 1.0 on both misses. A cropped pass returned `Tasks` at 0.5 on all eight. The crop took an additional 30–32 ms on the two misses. The product cannot assume a test position or select the correct reading by confidence here. Both errors remain in the totals.

## Comparing the same three reads

The first file lacks the requested word, the second is a byte-identical copy and the third contains it. Each of the four readers saw 72 such cases twice with a rotated execution order. The 576 timed trials all count, including misses. Each reader was already running. Each trial had fresh polling state. The QuietPhone time includes reading the PNG, local worker communication, recognition and matching. There were no premature successes.

| Warm reader | First file p50 | Duplicate p50 | Three files p50 / p95 | Correct transitions | Exact labels |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phone Harness, host default | 85.54 | 84.541 | 259.75 / 343.29 | 72/144 | 288/576 |
| Bilingual control | 100.63 | 100.353 | 307.70 / 420.57 | 138/144 | 537/576 |
| Automatic language and digest control | 95.45 | 0.150 | 191.81 / 249.25 | 144/144 | 575/576 |
| QuietPhone 0.7 | 96.47 | 0.189 | 193.12 / 270.44 | 144/144 | 576/576 |

All times in the table are milliseconds. The [stock reader](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py) used the host's English default. The two additional rows are local adaptations. The first sets Korean and English. The second also enables automatic language detection and reuses a previous reading after comparing full-file digests. Phone Harness used its 0.3 confidence floor, QuietPhone used 0.5. Exact labels are counted once on each initial picture in the first round. A transition succeeds only if the target is found on the last reading and neither earlier one.

QuietPhone's median time for this workload was **25.7% lower** than stock (1.35× throughput), **37.2% lower** than the bilingual control and **0.7% higher** than the automatic-language and digest control. On the 72 cases where all four succeeded, the medians in table order were 259.75, 310.86, 186.00, 184.71 ms. A first-file result alone does not show a benefit from reuse. The separate icon measurement resolved 287/288 centers, with a median error of 0.45 points. The remaining supplemental caption could not authorize an input. These tests do not compare app navigation, posting or device throughput.

## Four questions in one process

Over 30 alternating pairs the stream completed the full task first in 30 pairs. It reduced the median task time by 59.4% (2.47× throughput). Each question required a fresh image and a fresh simulated window confirmation. The test started the next question after checking the last answer. Real OCR ran in a separate process for both arms. The host and input sink were simulated with no added helper delay. The elapsed time includes interpreter and worker startup, the harness and final shutdown.

| 0.7, milliseconds p50 / p95 | Four processes | One observation stream |
| --- | ---: | ---: |
| First answer | 923 / 1,008 | 862 / 1,161 |
| Following answers | 734 / 907 | 97 / 193 |
| Full task | 3,137 / 3,451 | 1,272 / 1,632 |

A streamed answer is available on flush. Standalone timings include process exit. A client can use [observe](observe.md) when later questions depend on earlier answers. A grouped find is sufficient when all labels concern the same screen. These gains cannot be multiplied by the three-file comparison.

## Reproduce

Download the [0.7 benchmark archive](https://github.com/deximple/QuietPhone/releases/download/v0.7.0/quietphone-0.7.0-benchmarks.zip) for raw rows, pinned reader checks and commands. The tagged checkout includes [first-answer](../scripts/benchmark_first.py) and [four-question](../scripts/benchmark_observe.py) tests. Neither operates a real phone. The [0.8 plan](https://github.com/deximple/QuietPhone/blob/v0.7.0/docs/performance-next.md) records the remaining device checks, helper-free startup costs and the gap to 100×.
