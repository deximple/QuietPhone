# QuietPhone 0.11 performance plan

[0.10 results](performance-0.10.md) · [한국어 측정 결과](performance-0.10.ko.md) · [Earlier plan](performance-plan-0.10.md)

The next release should cut full-frame work and confirmation time. Bound each idea to one instrumented prototype and one focused revision. Keep an improvement only when it preserves the expected answers, existing refusals and cleanup. Carry unresolved work forward with a measured limit and the next test.

## The 100× gap

Divide each reference median by 100. Keep recognition, complete requests and speech on independent clocks.

| Workload | Reference median | QuietPhone median | 100× budget | Further reduction needed |
|---|---:|---:|---:|---:|
| Generated clock movement, grouped OCR | 65.867 ms | 33.772 ms | 0.659 ms | 51.3× |
| Generated theme change, grouped OCR | 86.581 ms | 116.796 ms | 0.866 ms | 134.9× |
| 0.9 device study, eight OCR calls versus one checked read | 1,218.66 ms | 1,151.66 ms | 12.187 ms | 94.5× |

The third row compares different boundaries and only illustrates a budget. One grouped upstream OCR pass on those device frames took 177.92 ms. The fastest measured window preflight alone took 618 ms and the fastest capture took 29.40 ms. Even indexing generated pixels at 2.55 ms exceeds the clock budget. A claim about complete device actions needs a matched driver comparison. Do not multiply a text preview improvement by a frame reuse ratio.

## Experiments in order

1. **Measure ordinary Home requests on a connected device.** Collect only the four preflight fields, capture, recognition and total time. Separate cold helper start and steady-state snapshot time. Record lock contention, at least 30 paired trials per host and any interruption. Test an officially supported warm transport if available. Keep a fresh window confirmation per request and both approval guards. First goal on the 0.9 host is a 30% median reduction, then p50 under 300 ms and p95 under 500 ms. Interrupt only QuietPhone's own snapshot. Measure return after a real takeover and confirm no leaked client or session.
2. **Close the full-frame gap.** Profile color conversion, frame transfer, Vision and layout work separately. Try one normalized image shared within a single read, then overlap independent preparation with full OCR. Use identical pixels, include unmodified labels, changes to targets, two weak labels, adjacent duplicates, clipped warnings, moving controls and varying fonts. Keep the same eight-second deadline across a crop and any fallback. Require exact decisions, no missed warnings and no input from partially read text. Beat the grouped reference median and p95 on both the clock and theme tasks. Keep counting the full refreshes.
3. **Test a path toward submillisecond updates.** Start with generated frames and evaluate whether a platform-provided region of change can be proved complete. Compare every region against a full-resolution independent oracle during testing. Discard the technique on one missed pixel, stale window, hidden surface or newly exposed warning. If full-frame work remains mandatory, publish its measured lower bound and focus on useful time per verified answer. No stale snapshots or reductions in safety sampling.
4. **Measure spoken requests end to end.** Use explicitly requested test speech, never store audio, and record `voice_ms.tail`, helper exit, parsing, device time and verification separately. Account for the final audio buffer and human pauses. Test adaptive endpointing only in preview. Include negation, late cancellation, the missing Notes case and two-app omissions. Require at least 98% exact intent and ordered labels on new phrases, zero unintended opens and p95 below 500 ms from the last audible block to a correct plan. Compare Skydive only when an equivalent task and timer are available.
5. **Repeat on two Mac and iPhone pairs before a production claim.** Predeclare the labels and scene mix, alternate the order, count refusals and incomplete work, and report the paired intervals for both median and p95. Measure startup through verified effect separately with one explicitly approved event per disposable fixture. Stop on ambiguity, a mirror takeover or an uncertain delivery. Keep messaging and cleaning tests synthetic. Require zero replay, no foreground activation, no pointer movement and no stale approval after reconnection.

The 0.10 preview and cancellation wins are useful independently. The 100× device goal remains open.
