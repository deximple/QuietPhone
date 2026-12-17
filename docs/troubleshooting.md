# Troubleshooting

| JSON `code` | What to do |
| --- | --- |
| `MIRROR_NOT_RUNNING` | Open iPhone Mirroring yourself. |
| `MIRROR_NOT_CONNECTED` | Connect the phone yourself. Do not dismiss the system screen with this tool. |
| `WINDOW_AMBIGUOUS` | Leave one portrait mirror window. |
| `PERMISSION_REQUIRED` | Grant Screen Recording and Accessibility to the Python you run. |
| `HUMAN_ACTIVE` | Stop using the keyboard and pointer, then look again. |
| `FOCUS_CHANGED` / `POINTER_CHANGED` | The Mac changed. If `delivery` is `submitted`, look at the phone before any new tap. |
| `TARGET_AMBIGUOUS` | Use a label that appears once. |
| `TARGET_NOT_FOUND` | The label was missing or sat in the window chrome. |
| `SENSITIVE_SCREEN` | Leave that screen yourself. |
| `DEVICE_IDENTITY_UNVERIFIED` | Run `session status`. Confirm again only for the window you accept. A moved window, a restarted mirror process, an expired approval, or a changed mirror generation drops the old approval. A title is not a model. |
| `DEVICE_BUSY` | Another QuietPhone process holds the lock. |
| `DELIVERY_UNKNOWN` | Do not tap again until `verify` explains the screen. |
| `UNSUPPORTED_ACTION` | That gesture is not in v0.1.0. |
| `UNSUPPORTED_OS` | This build only drives a Mac. |

`doctor` exits 0 when the report prints. Read `observation_ready`, `input_ready`, and `device_verified`. `ready` matches `input_ready`. `--strict` exits 3 when input dependencies are missing.
