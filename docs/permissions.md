# Permissions

Doctor and `permissions` call preflight checks only.

| Check | Used for |
| --- | --- |
| Screen Recording | OCR of the mirror window |
| Post event / Accessibility | Sending a window-local tap |
| Accessibility | Optional agent-desktop snapshot |

On the development host, the project Python reported all three as missing. iPhone Mirroring itself was running. QuietPhone did not ask macOS to grant anything.

Grant the permission to the interpreter you actually run (`uv run` uses the project virtualenv). A grant on Terminal does not automatically cover a different Python binary.

The background library can load while these permissions are still denied. Loading it is not proof that a tap will land.
