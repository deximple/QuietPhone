# QuietPhone 0.11 reader and speech measurements

[한국어](performance-0.11.ko.md) · [Summary data](evidence/2026-12-20/benchmarks-0.11.json) · [Raw timings and verifier](https://github.com/deximple/QuietPhone/releases/tag/v0.11.0) · [0.12 plan](performance-next.md)

**QuietPhone led at the median when a clock moved or a known appearance returned. Phone Harness led on every-frame changes near opposite edges.** Both readers got all 810 label decisions right on generated images.

A read-only 0.11 development trial on an approved iPhone stopped during calibration. The reader timed out waiting for the first response (`VisionTimeout`, `response`). It produced **zero paired device samples**. The one-time approval was cleared. There was no retry or input. See [0.9](performance-0.9.md) for older device observations.

## Paired recognition

One Apple silicon Mac, macOS 27.2.1, Python 3.12.7 and PyObjC 13.1. Each cell gives the median and nearest-rank p95 in milliseconds. One setup pair per scene was recorded separately. The reference is [Phone Harness OCR](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py).

| Generated change | QuietPhone, ms | Reference, ms | Median ratio (95% interval) | QuietPhone wins | Partial / full |
|---|---:|---:|---:|---:|---:|
| Moving clock | 32.274 / 111.902 | 82.572 / 119.119 | 2.558× (2.327–2.932) | 27/30 | 27 / 3 |
| Clock and alternating themes | 30.672 / 135.717 | 85.013 / 106.691 | 2.772× (2.228–3.156) | 24/30 | 24 / 6 |
| Also moving marks at opposite ends | 113.040 / 141.899 | 88.793 / 105.338 | 0.786× (0.739–0.877) | 3/30 | 0 / 30 |

Each pair used identical 800 × 1732 TIFF bytes. Each method checked the same eight present English labels and one absent label together. Order alternated. The upstream function reads a file prepared before the timer starts. QuietPhone starts from memory and also checks sensitivity, layout and icon geometry. The comparison excludes drawing, writing the reference file, top-level startup, approval, window checks, capture and input. No two adjacent pictures were identical.

The interval divides the reference median by the QuietPhone median and resamples complete pairs 10,000 times, using seed 110. Treat this as a descriptive check on one ordered series. The p95 ratios were 1.064, 0.786 and 0.742. The clock p95 interval includes 1. There is no consistent tail-latency lead.

A returning theme accounted for 12 of the 24 localized readings in the second case. The first encounter requires full recognition. A return must match all pixels outside the bounded change against an eligible full reading, with agreeing requested targets on both recent full reads. Both references age on each change. An affected target forces a full pass. The current frame supplies icon geometry. [Eligibility and limits](observe.md#home-screen)

The installed 0.10.0 package ran the same protocol separately. Its medians were 40.849, 109.142 and 99.948 ms, against 86.426, 86.013 and 71.028 ms in its own reference runs. It read the entire image on all 30 theme switches. Host conditions varied between runs. The distant-change case does not establish an absolute reduction in full-frame time.

## Preparation

`quietphone doctor --ocr --home --json` runs on generated text and a generated portrait. In one diagnostic, the small sample took 326 ms and the first portrait 18,347 ms, followed by 155 ms. Just before the main measurement, those times were 41,196, 18,052 and 124 ms. These are outside the paired results. Earlier attempts included Vision initialization errors on both readers and QuietPhone timeouts on full frames. Completed pairs measure throughput after setup. They do not establish startup reliability.

Check `data.ocr.ready` and `slow_start`. The five passes share 90 seconds of OCR time. The final portrait must also fit the normal eight-second live limit. A failed portrait diagnostic reports `failed_pass` and previously completed times. A successful diagnostic cannot approve a device or predict a different picture.

## Speech

Generated Korean and US English files, one CLI process per file, compiled helper already available. The original set scored 33/34, the new set 21/24 and the combined set 54/58, including expected refusals and cancellations. No unexpected open was proposed. File previews took 249.888 ms at the median and 479.575 ms at p95. The four misses were `메모 보여 줘`, `지도랑 달력 찾아 주세요`, `설정 실행해 주세요` and `Show Clock and Maps and Weather`.

The uncertain Korean find `설정하고 계산기 찾아 줘` recovered its first label in preview. An alternative must preserve all existing labels in order at its end. Execution cannot use this repair. A generated 900 ms signal followed by a 320 ms pause and another signal showed that a 260 ms cutoff clips the continuation. The [detector test](../tests/live/test_voice_endpoint.py) keeps the 400 ms interval. No microphone, spoken latency, Skydive run or app execution was measured.

## Reproduce

From this checkout with macOS, the required on-device dictation assets, Yuna, Samantha and ffmpeg installed, run these offline checks. Pass a local copy of the linked unmodified upstream module. The script checks its SHA-256 before loading it.

```sh
uv sync --locked --all-groups
uv run --locked quietphone doctor --ocr --home --json
uv run --locked python scripts/benchmark_grouped.py --reference /path/to/phone_harness/ocr.py --samples 30
uv run --locked python scripts/benchmark_voice.py --extended
```

For arithmetic only, extract the release benchmark ZIP and run `python3 verify.py` in its directory. It uses the standard library and requires no phone or speech model. All published rows are synthetic. The device outcome is a separate setup failure.
