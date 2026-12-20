# Roadmap

## v0.13.1, live open timing and Clock recognition

Track when a tap is submitted and when the first verified frame arrives. The [fresh-frame study](docs/performance-0.13.1.md) separates capture time from recognition, including misses and duplicate-title handling.

## v0.13.0, live Mac commands

Start and stop a bounded voice session from the [Mac app](docs/live.md). The local planner, optional CLI interpreters and timed window checks share the existing input gates. [Measurements](docs/performance-0.13.md) · [Next steps toward 100×](docs/performance-next.md)

## v0.12.0, system keyboard and drafts

Write one line without selecting a keyboard. Stop on a mismatch. [Drafts and limits](docs/guided-actions.md#draft-text) · [Remaining performance work](docs/performance-next.md)

## v0.11.0, returning Home layouts and first-use checks

The read-only stream can check a returning appearance. The generated portrait diagnostic separates preparation from a timed second read. Speech previews can recover missing leading labels in an uncertain Korean find. [Results](docs/performance-0.11.md) · [Performance priorities](docs/performance-next.md)

## v0.10.0, yielding the mirror and previewing a stream

An expired Home or fixture approval stops before the helper check. During a parallel takeover, QuietPhone cancels its own pending snapshot. A preview pipe accepts final text without a microphone or device. The [grouped comparison](docs/performance-0.10.md) shows where localized reading helps and where a full image still costs more. [0.11 experiments](docs/performance-plan-0.11.md) prioritize live preflight, full-frame reads and speech latency.

## v0.9.0, Home Screen checks and voice previews

Check several app labels on a single approved Home Screen and preview one Korean or English command locally. The [paired study](docs/performance-0.9.md) includes a real Home Screen, comparison with both one and eight upstream OCR calls, incomplete runs and synthetic speech. [0.10 priorities](docs/performance-plan-0.10.md) start with the measured cost of validating the approved window.

## v0.8.0, first reads and verification

Time alternating pictures offline with `quietphone benchmark --synthetic`. On an explicitly approved mirror, the [fixture command](docs/hardware-verification.md#read-only-timing) times fresh observations without tapping. The local worker loads only the necessary Vision classes for ordinary text. Verification counts the cost of a positive read toward the next check. See [0.8 results](docs/performance-0.8.md) and the [0.9 plan](https://github.com/deximple/QuietPhone/blob/v0.8.0/docs/performance-next.md).

## v0.7.0, bounded local OCR

The first read can prepare Vision as the window helper starts. The host interrupts a pending OCR exchange on a detected parallel conflict. Test the reader on generated text with `quietphone doctor --ocr`. See [0.7 measurements](docs/performance-0.7.md) and the [0.8 plan](https://github.com/deximple/QuietPhone/blob/v0.7.0/docs/performance-next.md).

## v0.6.0, successive read-only questions

An agent can keep one [private observation process](docs/observe.md) open across several requests. The reader also checks one missing caption in regular Korean or mixed-script layouts. See [0.6 measurements](docs/performance-0.6.md) and [next experiments](docs/performance-next.md).

## v0.5.0, one wait for several labels

`wait --any` and `wait --all` answer a group of questions about the same screen. Local timings separate host checks, capture and recognition. See the [0.5 measurements](docs/performance-0.5.md) and [0.6 plan](https://github.com/deximple/QuietPhone/blob/v0.5.0/docs/performance-next.md).

## v0.4.0, faster observations

A wait can recognize an unchanged capture without running Vision again. New targets and positive confirmations still get independent readings. See the [reader benchmark](docs/performance.md) and [next experiments](docs/performance-next.md) for the remaining capture, host and device costs.

## v0.3.0, labeled icons and verified results

A single tap can target a measured Home Screen icon and check all expected new labels or a known alternative. The [first trial](docs/verification.md#home-screen-trial) showed why a restored app page needs its own expected label.

A named app lookup, a Messages query and verified result movement are now available as [guided actions](docs/guided-actions.md). The Korean chat and room paths remain experimental.

## v0.2.0, parallel by default

`find`, `tap`, `verify`, and `wait` continue while you work in other Mac apps. `--mode strict` keeps the Mac-wide idle check. Both modes still require a verified target for taps and yield to the person using the mirror. The opt-in hardware test also defaults to parallel.

## v0.1.0, first public alpha

The first alpha introduced the command line, structured results, one-window selection, on-device OCR, strict and parallel modes, one background tap on a whole text label, `doctor`, and a dry-run skill installer.

The [v0.1 hardware records](docs/verification.md) cover ten parallel taps in a row, strict taps, strict refusals while a person worked, and yielding to a pointer on the phone window.

## Next

- Repeat approved, harmless app checks across different icon layouts and restored pages.
- Runs on more than one macOS version and more than one iPhone.

## Later

- Local stdio MCP, only if it keeps the same refusal rules and does not open a port.
- More background-safe gestures, each one measured first, with no foreground fallback.
- More OCR languages.
- Homebrew and PyPI, only after each install path is actually tested.

None of these will be added by weakening the checks in this release.
