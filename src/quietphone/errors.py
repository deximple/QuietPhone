"""Stable error codes. Messages may change; codes may not."""

MIRROR_NOT_RUNNING = "MIRROR_NOT_RUNNING"
MIRROR_NOT_CONNECTED = "MIRROR_NOT_CONNECTED"
DEVICE_IDENTITY_UNVERIFIED = "DEVICE_IDENTITY_UNVERIFIED"
WINDOW_AMBIGUOUS = "WINDOW_AMBIGUOUS"
PERMISSION_REQUIRED = "PERMISSION_REQUIRED"
HUMAN_ACTIVE = "HUMAN_ACTIVE"
TARGET_CHANGED = "TARGET_CHANGED"
TARGET_NOT_FOUND = "TARGET_NOT_FOUND"
TARGET_AMBIGUOUS = "TARGET_AMBIGUOUS"
TARGET_UNVERIFIED = "TARGET_UNVERIFIED"
EXPECTATION_PRESENT = "EXPECTATION_PRESENT"
FOCUS_CHANGED = "FOCUS_CHANGED"
POINTER_CHANGED = "POINTER_CHANGED"
SENSITIVE_SCREEN = "SENSITIVE_SCREEN"
UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
UNSUPPORTED_OS = "UNSUPPORTED_OS"
DELIVERY_UNKNOWN = "DELIVERY_UNKNOWN"
EFFECT_UNVERIFIED = "EFFECT_UNVERIFIED"
DEVICE_BUSY = "DEVICE_BUSY"
ACTIVITY_UNKNOWN = "ACTIVITY_UNKNOWN"
HOST_FAILURE = "HOST_FAILURE"
USAGE = "USAGE"

PUBLIC_CODES = (
    MIRROR_NOT_RUNNING,
    MIRROR_NOT_CONNECTED,
    DEVICE_IDENTITY_UNVERIFIED,
    WINDOW_AMBIGUOUS,
    PERMISSION_REQUIRED,
    HUMAN_ACTIVE,
    TARGET_CHANGED,
    TARGET_NOT_FOUND,
    TARGET_AMBIGUOUS,
    TARGET_UNVERIFIED,
    EXPECTATION_PRESENT,
    FOCUS_CHANGED,
    POINTER_CHANGED,
    SENSITIVE_SCREEN,
    UNSUPPORTED_ACTION,
    UNSUPPORTED_OS,
    DELIVERY_UNKNOWN,
    EFFECT_UNVERIFIED,
    DEVICE_BUSY,
    ACTIVITY_UNKNOWN,
    HOST_FAILURE,
    USAGE,
)

# Automatic retry is allowed only when nothing was submitted and a fresh
# observation can resolve the same request without repeating a side effect.
RETRYABLE = frozenset({TARGET_NOT_FOUND, TARGET_AMBIGUOUS, WINDOW_AMBIGUOUS})


class QuietPhoneError(Exception):
    """Base error. Subclasses distinguish delivery from refusal."""


class NotDeliveredError(QuietPhoneError):
    """The backend stopped before posting any event."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class DeliveryUnknownError(QuietPhoneError):
    """An event may have reached WindowServer. Do not post it again."""


class VisionTimeout(TimeoutError):
    """The native reader missed its deadline. No late result can be used."""

    def __init__(self, *args: object, stage: str | None = None) -> None:
        super().__init__(*args)
        self.stage = stage if stage in ("transfer", "response", "decode") else None


class ObservationExpired(TimeoutError):
    """A wait or post-action verification used its remaining observation time."""
