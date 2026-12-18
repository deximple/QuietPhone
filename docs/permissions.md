# Permissions

Doctor reads preflights. It does not prompt and it does not edit the permission database.

macOS gives these permissions to the app that is responsible for the process, not to the Python binary. From a terminal that is the terminal app. From an agent app it is that app. The same command can be allowed in one and refused in the other, so run `doctor` in the place where the agent will run.

Minimum grants, both on that app:

| Permission | Why |
| --- | --- |
| Screen Recording | Capture one mirror window for OCR |
| Accessibility | agent-desktop snapshot, and the post-event preflight on this OS |

Nothing else is required for v0.1.0. Full Disk Access, Input Monitoring, and Automation prompts are not requested.

`observation_ready` needs macOS, Python 3, PyObjC, Screen Recording, and a running mirror process.

`input_ready` also needs Accessibility, the post-event preflight, a loadable SkyLight tap symbol, agent-desktop on `PATH`, a working pointer hit test, and an interpreter path outside temporary directories. `tap` uses that same set. Accessibility false makes `input_ready` false and submits nothing.

`device_verified` stays false until a separate hardware run records it. Doctor does not set it.

`ready` is the same boolean as `input_ready`. It is not proof of a device.

On an unsupported host, or when SkyLight, agent-desktop, or the mirror process is missing, `input_ready` is false.

A grant to a terminal or agent app covers everything that app runs, not only QuietPhone. Remove it in System Settings, Privacy & Security, when you no longer need it.
