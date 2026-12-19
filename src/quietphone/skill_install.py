"""Copy the portable skill. The default is a dry run that writes nothing."""

import shutil
from pathlib import Path

from quietphone.config import SKILL_MARKERS
from quietphone.errors import USAGE
from quietphone.results import make_result, refusal


def _managed_skill(target: Path) -> bool:
    if target.is_symlink() or not target.is_file():
        return False
    return not SKILL_MARKERS.isdisjoint(target.read_text(encoding="utf-8").splitlines())


def skill_source() -> Path:
    return Path(__file__).resolve().parent / "data" / "SKILL.md"


def plan_install(dest: Path | None, *, apply: bool) -> dict[str, object]:
    source = skill_source()
    return {
        "source_exists": source.is_file(),
        "destination": str(dest) if dest else None,
        "apply": apply,
        "writes": bool(apply and dest and source.is_file()),
    }


def install_skill(dest: Path | None, *, apply: bool) -> dict[str, object]:
    source = skill_source()
    planned = plan_install(dest, apply=apply)
    if not source.is_file():
        return refusal("skill", USAGE, "The packaged skill file is missing.", "Reinstall QuietPhone.", retry_safe=False, data=planned)
    if not apply:
        return make_result(
            "skill",
            ok=True,
            message="Dry run. No skill directory was changed.",
            data=planned,
        )
    if dest is None:
        return refusal(
            "skill",
            USAGE,
            "An explicit destination is required to write the skill.",
            "Re-run with --apply --dest PATH.",
            retry_safe=False,
            data=planned,
        )
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "SKILL.md"
    if target.is_symlink() or (target.exists() and not _managed_skill(target)):
        return refusal(
            "skill",
            USAGE,
            "The destination already has a SKILL.md that QuietPhone did not write.",
            "Choose an empty directory.",
            retry_safe=False,
            data=planned,
        )
    shutil.copyfile(source, target)
    return make_result("skill", ok=True, message="Skill installed.", data=plan_install(dest, apply=True))


def uninstall_skill(dest: Path | None, *, apply: bool) -> dict[str, object]:
    planned = {"destination": str(dest) if dest else None, "apply": apply}
    if not apply:
        return make_result("skill", ok=True, message="Dry run. Nothing was removed.", data=planned)
    if dest is None:
        return refusal("skill", USAGE, "Pass --dest to uninstall.", "Choose the directory that was installed.", retry_safe=False, data=planned)
    target = dest / "SKILL.md"
    if not target.is_file():
        return refusal("skill", USAGE, "No SKILL.md was found at the destination.", "Nothing was deleted.", retry_safe=False, data=planned)
    if not _managed_skill(target):
        return refusal(
            "skill",
            USAGE,
            "Refusing to delete a SKILL.md that QuietPhone did not write.",
            "Remove it manually if you are sure.",
            retry_safe=False,
            data=planned,
        )
    target.unlink()
    return make_result("skill", ok=True, message="Skill removed.", data=planned)
