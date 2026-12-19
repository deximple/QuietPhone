"""One submission can have several possible destinations. Never infer app identity."""

from dataclasses import dataclass

from quietphone import errors
from quietphone.config import MIN_CONFIDENCE, WAIT_POLL_SECONDS
from quietphone.matching import whole_label_groups
from quietphone.models import OcrToken


@dataclass
class Verification:
    labels: tuple[str, ...]
    any_of: bool
    readings: int = 0
    previous: tuple[str, ...] = ()
    matched: tuple[str, ...] = ()

    def observe(self, tokens: list[OcrToken]) -> str | None:
        """Track exact, unique, confident labels present together in consecutive frames."""
        current = []
        groups = whole_label_groups(tokens, self.labels)
        for label, found in zip(self.labels, groups, strict=True):
            if len(found) > 1:
                return errors.TARGET_AMBIGUOUS
            if found and found[0].confidence >= MIN_CONFIDENCE:
                current.append(label)
        if not self.any_of and len(current) != len(self.labels):
            current = []
        self.matched = tuple(label for label in current if label in self.previous)
        self.previous = tuple(current)
        return None

    def delay(self) -> float:
        # Confirm a candidate promptly. Reduce work while a slow screen is unchanged.
        if self.previous:
            return WAIT_POLL_SECONDS
        return min(1.0, WAIT_POLL_SECONDS * max(1, self.readings - 1))

    def report(self, reason: str | None) -> dict[str, object]:
        # "matched" is selected from caller-provided strings. No OCR text is echoed.
        return {
            "policy": "any" if self.any_of else "all",
            "expected_count": len(self.labels),
            "readings": self.readings,
            "consecutive": 2 if self.matched else int(bool(self.previous)),
            "matched": list(self.matched) if reason is None else [],
            "reason": reason,
        }
