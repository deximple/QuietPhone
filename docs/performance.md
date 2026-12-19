# QuietPhone 0.4.0 reader measurements

See [0.5.0 measurements](performance-0.5.md) for the latest comparison, including a matched-language control with identical-file reuse.

A Mac read three synthetic PNGs per trial. The first lacked the requested label. The second was a separate file with identical bytes. The third changed to a screen with the requested label. Across 216 trials, the median time spent **reading those files** fell from 267.25 ms with stock Phone Harness to 206.39 ms with QuietPhone. A first read was slower in QuietPhone. These numbers exclude capture, helper startup, focus and permission checks, sleep, delivery and iOS. No phone was connected by the benchmark.

| Reader | First p50 | Identical p50 | Changed p50 | Three reads p50 / p95 | Correct transitions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phone Harness, host default | 88.29 ms | 86.69 ms | 86.57 ms | 267.25 / 435.61 ms | 108 / 216 |
| Phone Harness, Korean and English | 101.98 ms | 102.45 ms | 107.11 ms | 309.86 / 461.97 ms | 207 / 216 |
| QuietPhone 0.4.0, general wait | 102.69 ms | 0.187 ms | 102.93 ms | 206.39 / 335.49 ms | 216 / 216 |

The three-read median dropped 22.8% against the default and 33.4% against the bilingual control. On the 108 trials where all three readers found the transition, medians were 268.53, 309.86 and 205.92 ms respectively. No reader reported the requested label early. Each transition checks a single destination label. That test can pass even when a different caption is missed.

The identical-file step was about 464× faster than repeating the default Vision call. It compares a digest and copies the last miss. It still requires a fresh capture in the application. Even a clock, caret or PNG metadata change can eliminate this saving. Starting with a new image took 16.3% longer than the host default. **There is no 100× device result.**

## Accuracy and controls

| Reader | Korean list | Korean grid | English list | English grid | All exact labels |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phone Harness, host default | 0 | 0 | 144 | 144 | 288 / 576 |
| Phone Harness, Korean and English | 144 | 108 | 141 | 144 | 537 / 576 |
| QuietPhone general wait | 144 | 143 | 144 | 144 | 575 / 576 |

The default Vision language on this host was English. A diagnostic run enabling [automatic language detection](https://developer.apple.com/documentation/vision/vnrecognizetextrequest/automaticallydetectslanguage) in the bilingual Phone Harness reader also scored 575/576. The language setting explains the label improvement. Adding a digest check and copying its dictionaries took 0.114 ms at the median for that isolated operation. A caller can implement the same shortcut. Neither change is included in the stock row.

QuietPhone missed 건강 on one light, 480-point, 3× grid. Its measured targets landed inside 287 of 288 synthetic icons with median center error 0.45 points on the resolved targets. The bilingual reference simulation using a fixed 35-point offset landed inside 252 with median error 9.21 points. No action was sent. The benchmark compares geometry, not the ability to operate a real app.

Automatic language detection missed a cancel control and misread sparse chat controls in separate fixtures. Guided search and chat keep their existing language order. Disabling language correction or globally shrinking the image reduced accuracy in exploratory runs. Neither change shipped.

## Reproduction

Use the [0.4.0 benchmark kit](https://github.com/deximple/QuietPhone/releases/download/v0.4.0/quietphone-0.4.0-vision-benchmark.zip) for the generator, raw rows, control and rerun instructions. The host ran macOS 27.2.1 on arm64 with Python 3.12.13 and PyObjC Vision 13.1. The benchmark uses the working [Phone Harness reader at 8f1e0ff](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py) and the [repeated-read pattern](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/helpers.py#L673-L686). The older package failed Vision initialization here and was excluded. See [upstream fix #179](https://github.com/phone-harness/phone-harness/pull/179).

The generator makes 48 lists and 24 four-column grids with invented labels. The 72 starting images are shuffled in three rounds and the reader order rotates. Timings include file recognition and exact query matching after warmup. The corpus and icon score are evaluated outside the timer. Accuracy counts each starting image once with NFC case folding and position tolerance. Confidence thresholds are 0.5 for QuietPhone and 0.3 for Phone Harness. The total is the median of trial sums. All results come from a single development Mac and a known synthetic corpus.

For a real wait, inspect `data.readings`, `data.ocr_reused` and `data.elapsed_ms`. A tap reports `data.verification.ocr_reused` when verification runs. Each verified guided step reports its own reuse count. No screenshot or digest is returned. See the [next experiments and stop conditions](performance-next.md).
