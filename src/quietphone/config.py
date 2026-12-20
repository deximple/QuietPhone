"""Fixed product limits. These are policy, not tuning knobs."""

from quietphone import __version__

DEFAULT_MODE = "parallel"
MODES = (DEFAULT_MODE, "strict")
TARGETS = ("auto", "label", "home-icon", "room-start")
MAX_PHRASE_BYTES = 256
LIVE_ENGINES = ("quietphone", "agy", "claude", "codex", "grok")
AGY_MODELS = (
    "gemini-4-neon-low", "gemini-4-carbon-low", "gemini-helium-low", "gemini-4-hydrogen-low"
)

BUNDLE_ID = "com.apple.ScreenContinuity"
MIRROR_APP_NAMES = frozenset({"iPhone Mirroring", "iPhone 미러링"})
GENERIC_TITLES = frozenset({"", "iphone", "iphone mirroring", "iphone 미러링"})

MIN_CONFIDENCE = 0.5
MIN_QUERY_LENGTH = 2
SAFE_MARGIN_X = 8
SAFE_TOP = 36
SAFE_BOTTOM = 8
MIN_PORTRAIT_HEIGHT = 400
PORTRAIT_RATIO = 1.3
MIN_PORTRAIT_WIDTH = 80

IDLE_SECONDS = 1.5
FOCUS_GUARD_SAMPLES = 4
FOCUS_GUARD_INTERVAL_SECONDS = 0.025
# Timings follow the two upstream drivers. Without the prepare step, only the first press after a real
# activation of the mirror reached a real phone.
TAP_PREPARE_SECONDS = 0.12
TAP_HOLD_SECONDS = 0.05
TAP_SETTLE_SECONDS = 0.2
SESSION_TTL_SECONDS = 900
FIXTURE_MARKER = "QP-SYNTHETIC-QA"
FIXTURE_OBSERVE_ATTEMPTS = 4
FOCUS_TEST_SAMPLES = 20
MAX_FOCUS_SAMPLES = 200
VISION_TIMEOUT_SECONDS = 8.0
WAIT_POLL_SECONDS = 0.2
MAX_WAIT_SECONDS = 30
MAX_WAIT_LABELS = 20
OBSERVE_MAX_BYTES = 4096
OBSERVE_MAX_REQUESTS = 32
MAX_BENCHMARK_SAMPLES = 30
OBSERVE_IDLE_SECONDS = 30
SKILL_MARKER = f"quietphone-skill-marker: v{__version__}"
SKILL_MARKERS = frozenset(
    {
        SKILL_MARKER,
        "quietphone-skill-marker: v0.12.0",
        "quietphone-skill-marker: v0.11.0",
        "quietphone-skill-marker: v0.10.0",
        "quietphone-skill-marker: v0.9.0",
        "quietphone-skill-marker: v0.8.0",
        "quietphone-skill-marker: v0.7.0",
        "quietphone-skill-marker: v0.6.0",
        "quietphone-skill-marker: v0.5.0",
        "quietphone-skill-marker: v0.4.0",
        "quietphone-skill-marker: v0.3.1",
        "quietphone-skill-marker: v0.3.0",
        "quietphone-skill-marker: v0.2.2",
        "quietphone-skill-marker: v0.2.1",
        "quietphone-skill-marker: v0.2.0",
        "quietphone-skill-marker: v0.1.0",
    }
)

EVENT_RECORD_LENGTH = 0xF8
MOUSE_DOWN = 1
MOUSE_UP = 2
APP_EVENT = 13  # AppKit-defined event. Its subtype says activated or deactivated.
APP_ACTIVATED = 1
APP_DEACTIVATED = 2
