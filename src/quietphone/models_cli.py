"""Fixed planner options. CLI output may narrow these choices, never supply flags."""

import re

EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
AGY = {
    "gemini-4-neon": ("Gemini Neon", EFFORTS[:4]),
    "gemini-4-carbon": ("Gemini Carbon", EFFORTS[:3]),
    "gemini-helium": ("Gemini Helium", EFFORTS[:4]),
    "gemini-4-hydrogen": ("Gemini Hydrogen", EFFORTS[:4]),
    "claude-opus-5-5": ("Claude Opus 5.5", EFFORTS[:3]),
    "claude-sonnet-5-5": ("Claude Sonnet 5.5", EFFORTS[:3]),
}
AGY_MODELS = tuple(f"{key}-{level}" for key, (_, levels) in AGY.items() for level in levels)
CLAUDE = {alias: (alias.title(), EFFORTS[:5]) for alias in ("sonnet", "opus", "haiku", "fable")}
GROK = {
    "grok-4.7": ("Grok 4.7", EFFORTS[:4]),
    "grok-4.7-build-fast": ("Grok 4.7 Build Fast", ()),
    "grok-4.6": ("Grok 4.6", EFFORTS[:4]),
    "grok-4.5": ("Grok 4.5", EFFORTS[:3]),
}


def codex_model(value: object) -> bool:
    # Allow versioned GPT catalog slugs, never local paths, providers or option strings.
    return isinstance(value, str) and bool(
        re.fullmatch(r"gpt-[0-9]{1,2}(?:\.[0-9]{1,2})?(?:-[a-z0-9]{1,12}){0,3}", value)
    )


def selection(engine: str, model: str | None, effort: str | None) -> tuple[str | None, str | None]:
    """Resolve the exact worker option pair. No automatic substitution for a bad choice."""
    if model is None and effort is None:
        return None, None
    if not model:
        raise ValueError
    if engine == "agy":
        if model in AGY_MODELS and effort is None:  # Original combined model flag.
            return model, model.rsplit("-", 1)[-1]
        if model in AGY and effort in AGY[model][1]:
            return f"{model}-{effort}", effort
        raise ValueError
    if engine == "codex" and codex_model(model):
        levels = EFFORTS[:5] if model.endswith("-luna") else EFFORTS
    elif engine == "claude" and model in CLAUDE:
        levels = CLAUDE[model][1]
    elif engine == "grok" and model in GROK:
        levels = GROK[model][1]
    else:
        raise ValueError
    if effort is not None and effort not in levels:
        raise ValueError
    return model, effort
