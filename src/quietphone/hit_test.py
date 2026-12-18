"""Decide whether a topmost window number is the mirror.

The live path asks AppKit for the window under the pointer in the same
coordinate space as the mouse. Rectangle tests are not used: another window
can cover the phone, including on another display.
"""


def interpret_window_number(number: object) -> int | None:
    """Return a usable window id, or None when the hit test cannot be trusted.

    The desktop is itself a window, so zero means the hit test did not work.
    Zero, a negative number, or a non-integer is not a window id.
    """
    if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
        return None
    return number
