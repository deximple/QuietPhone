# 0.13 measurements

[Mac companion](live.md) · [한국어](live.ko.md) · [Next experiments](performance-next.md)

The measurements below have different boundaries. None is a phone response time or a comparison with Phone Harness. The host ran macOS 27.2.1 on Apple silicon. No live phone input or microphone recording was used.

## Window confirmation

The stock agent-desktop 1.0.2 executable checked an offscreen, nonactivating AppKit test window. It received the same explicit window ID and a full interactive-only, compact query in both conditions. The second condition also narrowed the search by the fixture's app name. A separate fixture with a nested button returned interactive refs with both argument lists. Each empty-window session started with one excluded warm-up. Eight checks per condition were interleaved in ABBA order across two sessions.

| Scope | Median | Range |
|---|---:|---:|
| Window ID | 137.472 ms | 126.032–198.218 ms |
| App and window ID | 91.397 ms | 86.410–99.474 ms |

The median fell 33.5% on this fixture. [Numeric samples](evidence/2026-12-21/window-filter.json) · [Reproduction script](../scripts/benchmark_window_filter.py). Run `uv run python scripts/benchmark_window_filter.py` on an authorized Mac. The script prints durations and a Boolean. In a separate exploratory run the first ID-only snapshot took 3.23 s. The medians exclude cold starts.

In the phone adapter the filter comes from the process with the expected bundle ID and PID. Only a known English or Korean display name can be added. The response must still match an allowed app, the exact window ID and zero interactive refs. No shallower tree, stored snapshot or second attempt is used. The existing helper executable and other skills remain unchanged.

In five repetitions with simulated Mac services, one worker handshake and one successful open previously made three helper confirmations and five OCR requests. The same test now makes one confirmation and four OCR requests. Worker startup checks the existing approval. The first full tap frame also performs the exact Home lookup. Both pre-press frames must show the layout and matching icon. Two independent positive readings follow submission. The separate user approval sheet and process startup are outside these counts. See [test_live.py](../tests/unit/test_live.py).

## Speech

Generated Yuna speech was fed to a development build of the on-device analyzer as 20 ms PCM blocks. The 400 ms quiet rule is included. For four short examples (stop, Home Screen, open Settings, open Clock), the last above-threshold input to final text took approximately 458–466 ms. A negative command remained negative. A longer Korean list lost words and a visibility question lost its verb. Those samples cannot authorize an action. These are selected synthetic checks, not an accuracy estimate. Real microphone input, interruptions during speech and latency to a verified app change remain unmeasured.

## Optional provider

One local account, agy 1.6.1, synthetic preview commands. Timings are single observations from development. No external planner received a phone screen. The clock starts with the worker processing a complete line. The selected CLI can start before that line.

| Planner | Command | Interpretation | Reported response-step output tokens/s |
|---|---|---:|---:|
| Gemini Neon Low | Find Clock, first request | 7,489 ms | 35.20 |
| Gemini Neon Low | Open Settings, same process | 4,718 ms | 10.31 |
| Gemini Helium Low | Find Clock, first request | 5,157 ms | 63.85 |
| Gemini Helium Low | Same intent, reused locally | 0.0402 ms | No call |

The rates use agy's completed agent-response step. The numerator may include reasoning. The rate excludes process setup and other steps, so it cannot predict end-to-end latency. These requests differ and cannot rank the models. Claude Code, Codex and Grok adapters were checked with offline protocol fixtures only. The local path makes no model call.
