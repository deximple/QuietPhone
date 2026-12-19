# QuietPhone 0.6.0 measurements

Keeping one reader open reduced the median time for four successive questions from **2.77 s to 1.16 s** on a Mac using generated screens. The main benefit came after the first question. Use [observe](observe.md) when the next question depends on the previous answer. Use a single grouped `find` or `wait` when all questions concern one screen.

The experiments use Apple Vision and local processes. They exclude live phone capture, real agent-desktop latency, iOS animation and input. The strict hardware preflight yielded to Mac activity. Nothing in these results establishes device throughput or a 100× end-to-end speedup.

## Four questions, four fresh screens

| Time measured | Separate CLI processes p50 / p95 | One observe process p50 / p95 |
| --- | ---: | ---: |
| Complete task, 30 pairs | 2,772 / 3,466 ms | 1,156 / 1,295 ms |
| First answer, 30 pairs | 725 / 918 ms | 701 / 843 ms |
| Subsequent answers, 90 per mode | 666 / 941 ms | 113 / 196 ms |

Both arms used 0.6.0 and the same interpreter, imports and four generated PNGs. Each pair alternated which arm went first. The parent looked for a measured Settings icon, waited for two labels on a list, verified 설정 on a mixed-script light list, and waited for either of two alternatives. The parent sent the next request only after receiving the preceding response. It checked each answer and required four fresh reads and four window checks with no submitted events. The simulator used a fake host and clock. All requested labels were already on their respective screens. No trial failed.

The wall clock includes startup, the Python test harness, real recognition, pipes and process exit. A standalone result is available to this harness after process exit. The first streamed result is available on flush. Task totals include the final close in both arms. The stream finished first in all 30 pairs. Its median task time fell 58.3% and its median follow-up latency fell 83.1%. First-answer time fell only 3.3%. Each arm made the same number of observations.

The table reports the release candidate. In an initial series of 30 pairs before adding the response index and timer, task medians were 2.97 s for four processes and 1.18 s for one. Both series are in the benchmark archive. These timings cannot be multiplied by the [0.5 single-frame grouping gains](performance-0.5.md).

## A separate test of mixed-script screens

We froze the caption recovery rule before evaluating 88 new generated images. They included 64 Korean labels among English words and 24 deliberately empty cells, lists and four-column grids, light and dark themes, 2× and 3× scale, four font sizes and reduced contrast. A correct answer required the whole word at the intended position. Each version saw each image once per series, in alternating order with a fresh read.

| Wait reader | Korean | All exact labels | False hits in empty cells | Fresh read p50 / p95 |
| --- | ---: | ---: | ---: | ---: |
| 0.5.0 | 57/64 | 1,023/1,032 | 0/24 | 105.52 / 135.07 ms |
| 0.6.0 | 64/64 | 1,030/1,032 | 0/24 | 109.58 / 142.78 ms |

Both readers misread Tasks as lasks on two low-contrast dark lists. All seven additional words were correct and none resolved to a tap target. The extra pass costs time. In the first series, before checking for solid-color crops, p95 was 122.99 ms for 0.5 and 155.07 ms for 0.6. On the same set after adding that check, the difference was 7.71 ms. The median on the 24 blank cases was 104.26 ms for 0.5 and 109.07 ms for 0.6. Both series and all failures are included.

The geometry only selects a region for recognition. No requested string is passed into that recognition step. Known weak or conflicting text prevents filling a gap. Successful supplemental matches carry `detail_only` on individual match records. They can inform a read-only answer and cannot establish an input location.

## Direct comparison with Phone Harness

The [pinned Phone Harness OCR module](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/ocr.py) and QuietPhone read a known corpus of 48 lists and 24 grids, in two shuffled rounds with rotating reader order. A trial reads a file without the target, a byte-identical copy, and a changed file with the target. The comparison includes matching. It measures readers, not the time for an agent to complete a phone task.

| Reader | First p50 | Duplicate p50 | Three reads p50 / p95 | Correct transitions | Exact labels |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phone Harness, host default | 92.03 ms | 89.73 ms | 279.99 / 353.74 ms | 72/144 | 288/576 |
| Same reader with Korean and English | 111.11 ms | 110.88 ms | 335.81 / 412.73 ms | 138/144 | 537/576 |
| Diagnostic with automatic language detection and duplicate reuse | 100.54 ms | 0.162 ms | 206.96 / 257.05 ms | 144/144 | 575/576 |
| QuietPhone 0.6.0 | 101.08 ms | 0.229 ms | 209.06 / 264.14 ms | 144/144 | 576/576 |

The host default was English. The two modified readers were local controls. The diagnostic adds automatic detection and a full-file digest with a copy of the previous result to the bilingual control. The confidence floors were 0.3 for Phone Harness and 0.5 for QuietPhone. No reader reported early success. This series preceded the check for solid-color crops. The only recovered caption in this corpus was on a nonuniform region. Exact labels count each image once and totals use the sum per trial. The median across all trials was 25.3% lower than stock and 37.7% lower than the bilingual control. The fully tuned control was about 1% faster. For the 72 transitions that all four readers got right, medians in the same order were 280.63, 352.84, 203.62 and 200.74 ms.

QuietPhone recovered the missing 건강 caption in the known corpus. A separate, untimed find still resolved only 287/288 icon centers. The recovered word was read-only. The median center error on resolved icons was 0.45 points, compared with 9.11 for the tuned control using the [fixed vertical offset](https://github.com/phone-harness/phone-harness/blob/8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0/src/phone_harness/helpers.py). Both put 287 points inside squares. No clicks or taps were sent.

## Reproduce

Use the [0.6 benchmark archive](https://github.com/deximple/QuietPhone/releases/download/v0.6.0/quietphone-0.6.0-benchmarks.zip) for raw data, the generator and instructions. The host was an arm64 Mac with macOS 27.2.1, Python 3.12.13 and PyObjC Vision 13.1. The four-question test is also in the checkout.

```sh
uv sync --locked
PYTHONPATH=. uv run --locked python scripts/benchmark_observe.py --samples 30
```

See the [0.7 experiments](https://github.com/deximple/QuietPhone/blob/v0.6.0/docs/performance-next.md) for live measurements, remaining errors and stop conditions.
