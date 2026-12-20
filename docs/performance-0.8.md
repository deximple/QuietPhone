# QuietPhone 0.8 measurements

[한국어 요약](performance-0.8.ko.md)

On a three-picture search, QuietPhone needed **137.01 ms** at the median and the [stock Phone Harness reader](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py) needed **189.95 ms**. This 27.9% reduction depends on the workload. Stock was faster on the first picture. A locally modified comparison reader was close to QuietPhone at the median and faster at p95.

All tests used generated pictures or a deterministic clock on one arm64 Mac running macOS 27.2.1, Python 3.12.13 and PyObjC Vision 13.1. No test here measured iPhone Mirroring, an app launch, control delivery or actual iOS latency. The device tests in the [0.9 plan](https://github.com/deximple/QuietPhone/blob/v0.8.0/docs/performance-next.md) remain open. Times below are milliseconds. The p95 is the nearest rank.

The timed code came from the first 0.8 candidate. Review subsequently limited the direct Vision binding to arm64 and preserved partial results when a benchmark is interrupted. The timed Mac used the arm64 path and no test was interrupted. Separate cancellation checks used the revised code.

## Try it without a phone

```sh
uv run --locked quietphone benchmark --synthetic --samples 6
```

This alternates a dark grid with a light list. The command checks the Korean Settings icon within two points of its expected center, the About row on the other screen, the common Clock label and the absence of the previous target. The first read includes worker startup. Subsequent reads use the same process and each requires full recognition. The time excludes drawing, interpreter startup and cleanup. For capture and preflight measurements on a prepared page, use the separate [approved fixture protocol](hardware-verification.md#read-only-timing).

## Same pictures, same query

The first image lacks a target, the next is a byte-identical copy, and a third image contains it. We rotated the order of four warmed readers over 72 cases in two rounds, each with a new polling state. All 576 trials contribute to latency, including failures. The clock includes file access, recognition, matching, and QuietPhone's worker communication. A correct transition requires exactly the intended sequence of absent, absent, present. There were no early successes.

| Reader | First p50 | Duplicate p50 | Three reads p50 / p95 | Correct transitions | Exact labels |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phone Harness, stock on this host | 62.53 | 62.222 | 189.95 / 288.66 | 72/144 | 288/576 |
| Local Korean and English setting | 72.35 | 72.582 | 225.07 / 310.87 | 138/144 | 537/576 |
| Local automatic language and digest control | 70.01 | 0.112 | 140.36 / 199.91 | 144/144 | 575/576 |
| QuietPhone 0.8 | 69.32 | 0.157 | 137.01 / 217.37 | 144/144 | 576/576 |

The pinned stock reader defaulted to English here. The second row adds Korean and English. The third also enables automatic language detection and full-file digest reuse. Those two modifications are experimental controls. We used the Phone Harness confidence floor of 0.3 and QuietPhone's 0.5. Exact counts cover each initial picture once. A separate untimed geometry check located 287 of 288 icon centers inside the intended icon with a median error of 0.45 points. A supplemental caption cannot authorize a tap.

QuietPhone finished first in 135/144 stock pairs. Among the 72 trials where all four succeeded, the medians in table order were 182.39, 223.34, 129.03 and 126.96 ms. To assess sensitivity to these particular scenes, we resampled all 72 initial images with replacement 10,000 times, retaining both rounds and all readers together. The central 95% of median reductions ranged from 23.1% to 30.8% against stock and from −3.7% to 5.8% against the most modified control. This describes variation within a generated corpus. It cannot predict variation across Macs. The tuned comparison was inconclusive, with 77/144 faster pairs for QuietPhone and an 8.7% slower p95.

## Repeating the comparison with the release wheel

A second series used the revised wheel in an isolated environment on the same Mac. We kept the same 72 scenes, two rounds, reader order and checks. Absolute times rose across all four readers. The stock comparison held up. The more closely matched control remained inconclusive at the median and faster at p95.

| Installed repeat | First p50 | Three reads p50 / p95 | Correct transitions | Exact labels |
| --- | ---: | ---: | ---: | ---: |
| Phone Harness, stock | 84.80 | 251.76 / 320.05 | 72/144 | 288/576 |
| Local Korean and English setting | 95.75 | 295.59 / 380.59 | 138/144 | 537/576 |
| Local automatic language and digest control | 89.81 | 183.44 / 236.73 | 144/144 | 575/576 |
| QuietPhone 0.8 wheel | 90.75 | 181.69 / 262.47 | 144/144 | 576/576 |

The installed reader took 27.8% less median time than stock and finished first in 136/144 pairs. Its p95 was 18.0% lower. On the 72 common successes the respective medians were 171.58 and 236.85 ms. The paired scene resampling range was 22.1% to 31.4% against stock and −6.5% to 5.3% against the most modified control. QuietPhone won only 60/144 pairs against that control with a 1.0% lower median and a 10.9% higher p95. No reader returned an early success. Both series are included in the archive, with the second under `installed-repeat`.

## Starting a new process

Each row is a separate run of 30 alternating pairs with identical pictures within a pair. Both sides launched fresh processes, imported host frameworks, checked a simulated window, required two known labels and resolved an icon on grid cases. The clock includes the harness and process exit. No capture delay was added. A helper either took a simulated 750 ms or was unavailable. A fresh check still preceded the read. Compare within a row because machine load varied.

| Reference | Helper | Reference p50 / p95 | 0.8 p50 / p95 | Median reduction | 0.8 faster |
| --- | --- | ---: | ---: | ---: | ---: |
| 0.7 | absent | 573.36 / 816.03 | 458.18 / 759.36 | 20.1% | 27/30 |
| 0.7 | 750 ms | 1,117.91 / 1,202.53 | 1,046.83 / 1,143.92 | 6.4% | 28/30 |
| 0.6 | absent | 492.04 / 736.59 | 438.89 / 630.89 | 10.8% | 26/30 |
| 0.6 | 750 ms | 1,254.48 / 1,369.09 | 1,065.32 / 1,155.31 | 15.1% | 30/30 |

0.8 resolves two public Vision classes first and loads full metadata for detail or chat requests. The helper path can prepare a bilingual sample while waiting. A pending real request takes priority. The median of the longest focus sampling gaps stayed around 30 ms in both 0.7 and 0.8. These are simulated callbacks. An earlier [20% goal](https://github.com/deximple/QuietPhone/blob/v0.7.0/docs/performance-next.md) against 0.6 on the checked path requires 1,003.59 ms on this series. The remaining gap is 61.73 ms.

## Four dependent questions

Each question used a fresh picture and a simulated window confirmation. Both arms used the real isolated Vision reader in 0.8. There was no added helper delay. Tasks include startup and shutdown. Stream steps end when the reply is available, standalone steps include process exit.

| 30 alternating pairs | Four processes p50 / p95 | One [observe stream](observe.md) p50 / p95 |
| --- | ---: | ---: |
| First answer | 543.26 / 723.78 | 506.21 / 640.32 |
| Later answers | 425.45 / 649.17 | 84.67 / 218.86 |
| Whole task | 1,837.68 / 2,308.97 | 897.17 / 1,213.44 |

One stream saved 51.2% at the median and finished first in all 30 pairs. This is a choice between two ways to use 0.8. It cannot be multiplied by a comparison against another reader.

## Two positive confirmations

A simulated clock combined five read costs from 50 to 400 ms with 21 page-ready times from 0 to 1,000 ms. The first prototype also changed the delay after a miss. It took 446 reads versus 397 in 0.7 and was slower in 18 cases. We kept the old backoff on misses. After a positive, the next fresh reading now starts at least 200 ms after the previous start and at least one 25 ms guarded interval after recognition ends.

The final schedule used 397 reads, took 50–175 ms less in each of 105 scenarios and changed median / p95 from 1,320 / 2,200 to 1,200 / 2,025. Each simulation required one mock press and release and two independent confirmations. The interval begins at the first verification capture. This is a scheduling model with a fake event sink.

## What stayed out of the release

- The 88 mixed-script regression screens yielded 1,030/1,032 exact labels, 64/64 Korean labels, zero false hits in 24 blanks and seven supplemental read-only labels. Two low-contrast English words were still misread. Full recognition took 66.87 / 97.38 ms at p50 / p95.
- Grayscale contrast normalization fixed those two cases. Both arms scored 552/552 on 48 additional screens and retained all 36 warnings. Normalizing every image raised p95 from 82.21 to 134.43 ms. Sampling the luminance range reduced the cost in a second run but still raised p95 from 108.55 to 121.75 ms. The extra pass stays experimental.
- Reading only changed strips reduced the median from 72.84 to 52.02 ms on 36 transitions, with eight disagreements and two new errors. Rechecking warnings reduced disagreements to five and new errors to zero in that set. The second median fell from 70.90 to 47.23 ms, but p95 grew from 103.30 to 136.12 ms. Both trials missed the 2× target. The product still reads the full changed picture.

## Reproduce

The [benchmark archive](https://github.com/deximple/QuietPhone/releases/download/v0.8.0/quietphone-0.8.0-benchmarks.zip) includes raw rows, a pinned reader hash, generated-scene scripts, the paired resampling program and exact commands. The [first-answer](../scripts/benchmark_first.py), [stream](../scripts/benchmark_observe.py) and [verification model](../scripts/benchmark_effect.py) scripts use a simulated host. Review the [0.9 plan](https://github.com/deximple/QuietPhone/blob/v0.8.0/docs/performance-next.md) for the remaining gap to 100× and the device release criteria.
