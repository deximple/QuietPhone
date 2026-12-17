"""Decide whether an interpreter path is stable enough for macOS permissions."""


def interpreter_is_stable(path: str) -> bool:
    """Permission grants stick to a durable binary, not a temp interpreter."""
    text = path.replace("\\", "/")
    if not text or text.endswith("/"):
        return False
    unstable = ("/tmp/", "/private/tmp/", "/var/folders/")
    return not any(part in text for part in unstable)
