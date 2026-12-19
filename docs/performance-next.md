# Performance plan after 0.4.0

The [0.4.0 measurements](performance.md) separate file recognition from work on a phone. The next release should improve how long a person waits for a correct result. Measure on the same Mac, screen sequence and language configuration. Report p50, p95, errors, misses and wrong actions separately. Do not multiply independent stage speedups.

## Next version · 0.5

| Order | Problem and experiment | Proposed acceptance test |
| --- | --- | --- |
| 1 | A real mirror can change the clock, cursor, PNG metadata or compression even while the desired control stays still. Measure the share of identical files, the time in the helper, capture, recognition, focus checks and time waiting for iOS. Use counts and durations only. | A reproducible baseline for a harmless label wait, a verified app transition and a synthetic multi-page list. Record cold and warm runs separately, at least 30 successful observations per scenario with all failures reported. |
| 2 | Capture and helper startup can dominate a short command. Prototype in-memory capture of the selected window and compare it with the current private file path. Benchmark a scoped, warm helper with a fresh snapshot per action. | At least 20% lower median elapsed time for the affected task, no p95 regression and identical refusal behavior for a changed window, Space, focus, expired approval, missing permission or partial capture. |
| 3 | Newly changed screens still require full accurate recognition. Test exact changed-region detection for read-only waits. Include a boundary margin and a full-frame fallback for moving layouts, uncertain bounds, duplicates or authentication cues. | At least 2× faster changed-frame processing on held-out screens before shipping. No new early success, missing safety cue or false unique match. Keep full independent recognition for targets and both positive confirmations. |
| 4 | Automatic language detection lost a Korean grid caption and failed on sparse chat and search controls. Cover small captions, mixed languages, low contrast, large text, alternate icon sizes and lookalikes. | Recover the missed caption, retain the guided fixtures and meet or beat 0.4 on a separate unseen corpus. Never fill missing text from the requested label or a fixed position. |

## Beyond 0.5

- Compare the same bounded task on a stock and a tuned Phone Harness reader. Include an identical-frame guard on both as a control. Measure how many reads an agent actually requests and how often a full pass is necessary.
- If capture and analysis still dominate, prototype one bounded observation per goal that evaluates multiple expected labels in a single pass. Measure the entire command and the number of agent round trips. Keep a single device lock, current approval checks and a fresh screen before any input. No daemon or stored screen history is required for the experiment.
- The 100× target for a workload means elapsed time at most 1% of the comparable baseline at the same correctness level. Repeated-file speed alone cannot establish a 100× device result. If required phone transitions and independent checks exceed that budget, report that lower bound and optimize only the remaining work.
- Time-box each candidate to one instrumented prototype and one focused retry. If the benefit disappears on a second sample, falls below the proposed gate or costs accuracy, retain the comparison, name the limiting stage and move on. Never shorten a safety check, relax confidence, replay an input or hide a failure for a speed target.

Real inputs require a separately approved, harmless target. Use synthetic recipients, fixture data and a fake event sink for messaging and physical-device commands.
