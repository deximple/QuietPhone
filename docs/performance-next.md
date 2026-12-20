# QuietPhone performance plan after 0.13.1

[0.11 evidence](performance-0.11.md) · [한국어](performance-0.11.ko.md) · [Previous plan](performance-plan-0.11.md)

The next milestone is a reliable first Home read and a fair device comparison. Test one idea and one focused revision per bottleneck. Retain improvements only with matching answers and the original refusals. Publish failures, including setup failures. Move uncertain results forward with the measured limit and the next experiment.

## After the [0.13.1 fresh-frame study](performance-0.13.1.md)

1. Use the first full capture and the second reading as separate timing bins. Measure the initial agent-desktop session start and the first interactive window check independently. Starting an empty session alone did little on the local fixture. Avoid paying for another snapshot before the command.
2. On the generated single-caption task, first reach the reference median of 66.048 ms while retaining every warning and both icon locations. A 100× target would mean 0.660 ms. The measured capture time alone exceeds that budget. Keep changes to a single measured bottleneck and retest the independent light and dark cases.
3. Benchmark the last audio buffer, final text, host submission, first verified capture and receipt on separately approved commands. Instrument the time of interruption independently. A stop time cannot serve as a successful latency. A background driver that requests foreground ownership is unsuitable for repeated shared-Mac trials. Use an isolated device fixture for future comparisons or keep the comparison read-only.
4. Measure the cost of incomplete first animation frames before changing the verification cadence. Keep two fresh positive destination readings, stable geometry and no replay. Test the heading and tab layout in both languages and across clock tabs, including weak or missing labels.

## 0.14 priorities after [the 0.13 checks](performance-0.13.md)

1. Capture authorized cold and warm samples of `window_check`, full device time and last voiced buffer to verified effect. Compare ID-only and app-filtered checks on the same hardware. Report missing pairs, p50, p95 and failures. Stop at any handoff.
2. Test Korean multi-label accuracy and a late spoken cancellation on real microphones. Keep a 500 ms target for final recognition and local planning separate from a verified device effect. Do not shorten the silence gate unless delayed negations remain intact.
3. Compare the same fixed instruction across available providers with fresh sessions and reused processes. Keep the on-device path first. Reusing a plan is a separate measurement. If live service latency dominates after one focused change, document the remaining budget and move on.
4. Validate macOS grants after upgrade and cold start, then assess Developer ID signing and notarization before broad distribution.

## The 100× target

These budgets use one grouped Phone Harness OCR call on each generated picture. Divide its median by 100, then compare the measured QuietPhone median to that budget. Do not multiply improvements across different tasks.

| Generated case | Phone Harness | QuietPhone | Budget | Reduction still needed |
|---|---:|---:|---:|---:|
| Clock | 82.572 ms | 32.274 ms | 0.826 ms | 39.1× |
| Repeated themes | 85.013 ms | 30.672 ms | 0.850 ms | 36.1× |
| Distant changes | 88.793 ms | 113.040 ms | 0.888 ms | 127.3× |

These are image budgets only. The 0.11 device calibration timed out. The last complete 0.9 device study included a 178 ms grouped OCR reference and additional window checks on the QuietPhone side. Establish matched endpoints before estimating a device speedup.

## Order of work

1. **First-use reliability.** The short sample can succeed while portrait recognition stalls. Run `quietphone doctor --ocr --home --json` before arranging a phone session. Track the first pass and the immediate repeat in separate bins. On two Macs, run generated full-size grids, dense labels, light and dark pages and distant changes after ordinary idle intervals. Record every initialization failure. Investigate model compilation with generated data only. A GPU selection experiment failed to establish a reliable start. Test a prepared, bounded worker in the same read-only session. Keep the eight-second live deadline, no background daemon and no retry. Require at least 30 consecutive correct prepared checks per host, with p95 below 500 ms and no late results.
2. **Actually new screens.** Move full-image indexing off the critical path when two distant changes already prove a full read is necessary. Compare sharing one normalized image with doing work in the worker. Check the full pixel oracle, weak captions, neighboring duplicates, warning fragments, changed labels, font sizes and moving controls. Recompute icon geometry every time. Keep only approaches that reduce both median and p95 in the distant-change case without hurting the other two or missing a warning.
3. **Bound the submillisecond experiment.** First time the cost of handling all pixels without OCR. If a supported source of changed regions can be shown complete on a selected window, compare against every full-resolution pixel on generated scenes. Discard it on any missed change, covered window, untrusted reference or stale result. Keep status, focus and session checks independent. If that fixed work already exceeds the budget, publish the lower bound.
4. **Get a matched device baseline.** On two approved Mac and iPhone pairs, measure consent checks, helper preparation, window confirmation, capture, recognition and the complete verified answer separately. Declare labels and conditions in advance. Count refusals, alternate comparable methods and keep 30 pairs per host. First aim for median under 300 ms and p95 under 500 ms per guarded read. Keep each request interruptible, stop on a takeover and close the session on error. Benchmark writes only in a separate, explicitly authorized disposable fixture with one event, no activation, no pointer movement and no replay.
5. **Speech.** Investigate the four misses in the 58-case set, including list order and missing labels. A 260 ms cutoff ended during a 320 ms gap in a generated test. Evaluate speculative recognition with a cancellation window in preview only. Retain finalization before any plan. Require 98% exact intent and ordered labels on a new spoken set, no unintended opens and p95 under 500 ms from the final audible block to the correct plan. Compare Skydive only with equivalent audio and timing boundaries. Never retain microphone audio.

The production decision still requires multi-host evidence, cold-start reliability, and a verified handoff during a real conflict.
