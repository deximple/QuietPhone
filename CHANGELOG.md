# Changelog

## [0.1.0] - 2026-12-18

First public alpha.

### What is in it

- `find`, `verify`, and `wait` read one iPhone Mirroring window with on-device OCR and return only matching labels.
- `tap --text` presses one label whose whole text matches, in the background. It does not bring the window forward, move the pointer, type, or use the clipboard.
- `strict` mode, the default, waits until the Mac is idle. `parallel` mode, experimental, keeps working while you use other apps.
- Both modes refuse when the mirror has the foreground or the keyboard, when the pointer is on the phone window, or when that cannot be determined.
- `session confirm` approves one window for 15 minutes. A tap also needs agent-desktop to confirm that window.
- `doctor` separates observation, input, and device verification, and checks that the pointer hit test works.
- Every command returns the same JSON keys. A tap is `submitted`, its effect is checked separately, and unknown delivery is never sent again.
- Sensitive, paused, and disconnected screens are refused without echoing their text.
- A synthetic test page, an opt-in hardware test, and opt-in read-only checks of the macOS adapters.
- A portable agent skill with a dry-run installer.

### Found on a real iPhone and fixed before release

- The pointer hit test answered 0 for every point, so parallel mode did not notice a pointer on the phone window. It needed a shared application, and 0 is now treated as unknown.
- `tap` pressed a longer label that contained the text, such as "Don't Allow" for "Allow".
- Only the first press after a real activation of the mirror reached the phone. A tap now tells the mirror app it is active, presses, and tells it it is inactive again.
- Safari on the phone did not run scripts in a `data:` page, so the prepared test page counts taps with CSS.

### Known limits

- One gesture. No typing, scrolling, or icon-only buttons.
- More than two taps in a row, and strict mode with the final tap sequence, have not been measured on a phone.
- Tested on one Mac, one macOS version, and one iPhone.
- The tap depends on a private macOS interface.
