"""The version that tells every skill a user's dashboard page is out of date stays true."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "chief-of-staff"
PINNED = Path(__file__).parent / "fixtures" / "dashboard-page.json"


def version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def page_version() -> str:
    text = (PLUGIN / "references" / "registry-layout.md").read_text(encoding="utf-8")
    match = re.search(r"page was last changed in version \*\*([\d.]+)\*\*", text)
    assert match, "registry-layout.md must name the version the page last changed in"
    return match.group(1)


def digest() -> str:
    files = sorted((PLUGIN / "templates" / "dashboard").iterdir()) + [PLUGIN / "scripts" / "build_dashboard.py"]
    return hashlib.sha256(b"\0".join(f.name.encode() + b"\0" + f.read_bytes() for f in files)).hexdigest()


def permissions() -> list[str]:
    spec = importlib.util.spec_from_file_location("build_dashboard", PLUGIN / "scripts" / "build_dashboard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    google = [f"{server}/{tool}" for server, tools in module.GOOGLE.values() for tool in tools]
    microsoft = [f"{module.MICROSOFT_SERVER}/{tool}" for tools in module.MICROSOFT.values() for tool in tools]
    return sorted(google + microsoft)


def test_a_changed_page_names_its_version() -> None:
    pinned = json.loads(PINNED.read_text(encoding="utf-8"))
    assert digest() == pinned["sha256"], (
        "The dashboard page changed. Set the version in registry-layout.md (Keeping the dashboard current) to the "
        f"one being released, and both it and sha256 {digest()} in {PINNED.name}."
    )
    assert page_version() == pinned["version"]


def test_the_page_version_is_not_ahead_of_the_plugin() -> None:
    plugin = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))["version"]
    assert version(page_version()) <= version(plugin)


def test_new_permissions_are_asked_for() -> None:
    pinned = json.loads(PINNED.read_text(encoding="utf-8"))
    skill = (PLUGIN / "skills" / "dashboard" / "SKILL.md").read_text(encoding="utf-8")
    asked = re.search(r"\*\*Older than ([\d.]+)\*\*", skill)
    silent = re.search(r"`dashboard\.version` is ([\d.]+) or newer", skill)
    assert asked and silent and asked.group(1) == silent.group(1) == pinned["ask_before"]
    added = sorted(set(permissions()) - set(pinned["permissions"]))
    assert not added, (
        f"The page now also uses {added}. Raise the version in the dashboard skill (Update in passing) under which "
        f"the user is asked, then ask_before and permissions in {PINNED.name}."
    )


def test_every_skill_the_user_talks_to_looks_at_the_page() -> None:
    for skill in ("radar", "brief", "prep", "prepare", "recall", "weekly-review"):
        text = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        assert "Keeping the dashboard current" in text, skill
