# ADR 0001 — Python core, window-local input, no foreground fallback

## Status

Accepted for v0.1.0.

## Context

Existing MIT-licensed tools can drive iPhone Mirroring. phone-harness posts SkyLight records and also calls `_SLPSSetFrontProcessWithOptions`. iphone-mirror-mcp posts records without that call, and also types, scrolls, and picks the largest window. iphone-use is a skill for ordinary computer-use, which activates the mirror and uses the clipboard. agent-desktop is headless for accessibility trees, and the phone UI inside the mirror is not an accessibility tree.

The product requirement is that the person keeps the Mac.

## Decision

- Python 3.12 and uv.
- PyObjC only on macOS, loaded from `live_mac.py` when a command needs the host.
- One public input: tap a unique OCR label.
- Post mouse-down and mouse-up to a window id. Do not call the set-front SkyLight entry point.
- If that post cannot be done, return a refusal. Do not click the desktop.
- Tests inject a platform. Hardware tests are opt-in.

## Consequences

Typing, scrolling, and dragging are unsupported until a background-only version is measured. A private API can break on a macOS update. Phone-side effect is unverified until a later observation.

## 0.3 update

Guided lookup, Messages result scrolling and limited Korean app controls now have separate verified paths. General keyboard, scrolling and gesture commands remain unavailable. See the [current architecture](../architecture.md#guided-actions-in-03).
