# QuietPhone 0.9 on a real Home Screen

[한국어](performance-0.9.ko.md) · [Aggregate data](evidence/2026-12-20/home.json) · [0.10 plan](performance-plan-0.10.md)

A single grouped request verified eight app icons in **1,151.66 ms** at the median on the final development run. Eight separate Phone Harness OCR calls on each identical source picture took **1,218.66 ms** in total. QuietPhone won **6 of 12** pairs, and its slowest cases took longer. Running Phone Harness OCR once for all eight queries took **177.92 ms**. Its device driver was outside this test. The data do not establish a consistent speed advantage.

## What was paired

On 20 December 2026 (Korea time), one person approved read-only tests of a connected Home Screen. The development Mac used macOS 27.2.1 on arm64, Python 3.12.13 and PyObjC 13.1. Device model and iOS version remained unverified. No tap, app launch, clipboard or phone settings change was part of the comparison.

1. Each series started a `quietphone observe --home` stream. The test disabled input and required the approved window. The first frame calibrated eight labels present in both readers. The comparison selected the first eight sorted shared unique names that QuietPhone identified as confident measured icons. This favors easy, previously recognized labels. It measures repeat agreement only. There was no independently annotated ground truth.
2. Each request rechecked the window and took a fresh full-resolution lossless TIFF. After QuietPhone accepted the frame, a separate local process ran the unmodified [Phone Harness OCR function](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py) on those same bytes through an unnamed temporary file. The harness verified the module's SHA-256 and compared whole normalized labels using the upstream 0.30 confidence cutoff. It did not run a second mirror controller. The [upstream capture path](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/background.py#L129-L162) ordinarily uses a different image path.
3. The [single-query helper](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/helpers.py#L199-L204) reads a screen per call. We measured eight OCR calls per frame and also scored **all eight labels using just the first OCR call**. The latter is the relevant efficient baseline for a client that already groups lookups. The reference clock includes only `recognize`. It excludes acquisition, file writing, IPC, driver setup and filtering. It does not check the icon geometry.
4. The QuietPhone checked clock includes the lock, window, permission and conflict checks, capture, recognition, matching and final guards inside the read. It excludes CLI launch, output and stream teardown. Its recognition interval includes image handling, worker communication and layout. A small timing hook also collected anonymous measurements. The comparison retained no app names or images.

## Four versions of the same task

Times in milliseconds, median / nearest-rank p95. One pair is one fresh image. The rows came from separate successive runs with varying host load. Only compare columns within the same row.

| Reader under test | Pairs | Checked QuietPhone | Upstream eight calls | Checked wins | QuietPhone recognition | Upstream grouped once |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full image | 4 | 801.81 / 1,196.68 | 1,096.31 / 1,267.89 | 3 | 206.50 / 217 | 122.54 / 208.02 |
| Wide changed strip | 20 | 589.67 / 674.01 | 791.54 / 918.75 | 20 | 229 / 254 | 100.36 / 125.23 |
| Tiled, require identical words | 20 | 722.41 / 1,135.85 | 903.58 / 1,275.52 | 17 | 249 / 334 | 109.77 / 150.91 |
| Selective read | 12 | 1,151.66 / 2,634.16 | 1,218.66 / 1,750.05 | 6 | 151 / 650 | 177.92 / 208.04 |

Every method matched the eight selected names on every completed pair, 448 checks per method across 56 pairs. No two consecutive captures were identical. The wide and first tiled variants always fell back to full recognition. The selective variant accepted a local update on 10 of 12 frames. The ten had a median recognition time of 139 ms. The other two had a median of 627.5 ms. After these measurements we added another veto for a new requested label in crop padding, counted whole names in one scan and allowed one full read of the same image when a partial pass loses the layout. Those changes have generated regression coverage. The release wheel has no separate physical timing series.

The selective run spent a median 902 ms in preflight (p95 1,896), 40.18 ms in capture (p95 135.42) and 151 ms in recognition (p95 650). Medians do not add. The slowest 5% estimate on 12 pairs is just the maximum. The first calibration read took 3,011.16 ms checked and 662.65 ms for the reference OCR call. It had a different purpose and was kept outside the 12 repeat pairs.

Dividing the reference median by QuietPhone's gives **1.058×** for eight calls vs one checked group, with an illustrative 95% paired bootstrap interval **0.845–1.206×**. For one upstream OCR call vs QuietPhone recognition, it gives **1.178×** and **0.662–1.572×**, also six wins. Taking the median of the eight individual call times per frame gives 135.66 ms across the final series. Results depend on which call is used. Each interval uses 3,000 paired resamples with replacement (seed 1296). Consecutive samples from one device are correlated. QuietPhone always ran first to check each frame before sharing it locally. There is no random order, independent hardware replication or proof of a general speedup.

## Stops and limits

The initial full-image series stopped on `DEVICE_IDENTITY_UNVERIFIED` after four pairs. Both 20-pair runs finished. The last series requested 16 timed pairs and stopped on `MIRROR_NOT_CONNECTED` after 12. The test wrapper could also stop if another agent needed the device. The status does not establish the underlying cause. No failed or missing sample was counted as a successful observation.

Earlier setup attempts stopped on sensitive content, an interactive mirror prompt or an eight-second Vision deadline. A generated diagnostic also encountered a long native model compilation. That observation does not diagnose every hardware timeout. A separate 12-read exploratory stream showed changing pixels and motivated the crop experiment. It used a different query and was excluded from this comparison. The normal deadline, no-replay policy and independent confirmation reads remain in place.

## Voice preview

The [synthetic test](../scripts/benchmark_voice.py) generated 34 English and Korean files with the local Samantha and Yuna voices. It checked the exact intent and ordered targets, including correct cancellations and refusals. One run matched 16/16 pilot and 16/18 held-out prompts. The two errors were an unrecognized Notes request and a two-app request reduced to Calculator alone. Neither caused a phone action. Low-confidence live execution is now blocked. Four pilot finds benefited from a preview-only second decoding.

| Generated audio | Cases | Median / p95 (ms) |
| --- | ---: | ---: |
| Preview CLI, including process startup, cached Swift build | 34 | 295.21 / 499.44 |
| Primary speech finalization on accepted plans | 24 | 59.31 / 138.76 |
| Repeat CLI with regenerated files | 34 | 322.08 / 485.74 |
| Repeat primary finalization on accepted plans | 24 | 65.63 / 145.86 |

The repeat also matched 32/34 with seven uncertain previews. Generation time is excluded. Finalization begins after feeding samples. It omits speech, microphone endpoint detection, preparation, repair and any device work. A generated 48 kHz input stream separately exercised conversion and silence detection. Continuous sound and silence reached the time limit without dispatch. No physical microphone or live spoken action was tested.

[OpenAI's Skydive announcement](https://openai.com/index/meet-skydive/) compares computer use with an earlier ChatGPT experience. It supplies no matched voice-to-verified-iPhone timing for this workload. Its multiplier cannot establish QuietPhone voice performance. [Skydive controls](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac) also distinguish action speed from model behavior.

The release benchmark archive includes numeric paired rows, a Python checker, generated preview results and the voice reproduction script. It excludes private screen data. To run independent checks, see [Home Screen measurements](hardware-verification.md#home-screen-timing), [voice setup](voice.md) and the [next test design](performance-next.md).
