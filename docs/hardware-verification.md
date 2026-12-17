# Hardware verification protocol

Do not run this during ordinary tests, install, or import.

## Before a session

- The person names the phone and confirms the mirror was connected by hand.
- No other automation is driving it.
- A different Mac app is in front.
- The target is a synthetic screen, not mail, messages, photos, passwords, or payments.
- The person has given a time window.

## Allowed actions

One unique harmless label. Then `verify` or `wait`. If the person types or moves the pointer, stop. Do not repeat a tap whose delivery is unknown.

## Record

Separate observations from guesses:

- attempts, refusals, submitted events, verified phone-side effects
- foreground, keyboard, and pointer samples, including the sample count
- tap latency and OCR latency if measured
- false matches and what the recovery did

Do not store screenshots or the window title in git.

## Current suite

`tests/hardware/test_opt_in.py` is marked `hardware` and is excluded by default. Forcing the marker fails the test instead of touching the phone. A future authorized run replaces that failure with a scripted synthetic page.
