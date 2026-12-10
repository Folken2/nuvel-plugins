#!/usr/bin/env python3
"""Build the chief-of-staff dashboard page from the newest `config` document.

    python3 build_dashboard.py --config CONFIG --out dashboard.html [--manifest capabilities.json]

CONFIG is the text of the registry's newest `config` document (Markdown, or the
plain text a storage connector returns for a Google Doc). The page is always the
same template (templates/dashboard/) with one settings block filled in from the
config: no task, email or calendar data is ever written into it; the page reads
those live through the viewer's own connectors. Same config in, same page out.

Prints `version: ...`, `capabilities: {...}` (pass it unchanged to the Artifact
publish) and `result: ok`. Exit codes: 0 ok, 1 the config is missing something
(each problem printed as `error: ...`), 2 bad usage. Storage on Google Drive or
on OneDrive / SharePoint through the Microsoft 365 connector. Standard library only; Python 3.8+.
Contract: references/dashboard.md.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
TEMPLATE = PLUGIN / "templates" / "dashboard"
LANGUAGES = ("en", "ca", "es")  # UI strings; any other owner.language shows English UI

# Exact upstream tool names the page calls.
GOOGLE = {
    "drive": ("Google Drive", ["search_files", "read_file_content", "create_file"]),
    # get_thread: the Mail view and Claude's context; search_threads: people the user writes to;
    # unlabel_thread / label_thread: archive, mark read, mark unread;
    # list_drafts: the Drafts folder;
    # forward / send_message: only a Send button (a reply, or Delegate), on the user's click.
    "mail": ("Gmail", ["get_thread", "create_draft", "search_threads", "forward", "send_message",
                       "unlabel_thread", "label_thread", "list_drafts"]),
    "calendar": ("Google Calendar", ["list_events", "create_event"]),
}
# One connector for files and calendar. Tested live 2026-12-09: read_resource lists a folder
# (one text item per child) and reads a file's text; sharepoint_upload_file creates a file and
# refuses an existing name (CONFLICT); outlook_create_event without attendees invites nobody.
MICROSOFT_SERVER = "Microsoft 365"
MICROSOFT = {
    "drive": ["read_resource", "sharepoint_upload_file"],
    # Mail, the same features as Gmail: search and read (read_resource, above); a reply draft, whose
    # recipient or subject the user may change (update_draft; delete_draft if that fails, so no draft is
    # left to the wrong person); modify_labels: archive; send_draft only for a reply's Send;
    # forward / send_mail only for the Delegate button's Send.
    "mail": ["outlook_email_search", "outlook_create_reply_draft", "outlook_create_draft", "outlook_update_draft",
             "outlook_delete_draft", "outlook_forward_mail", "outlook_send_mail", "outlook_send_draft",
             "outlook_modify_labels"],
    "calendar": ["outlook_calendar_search", "outlook_create_event"],
}
OUTLOOK_RE = re.compile(r"outlook|microsoft")
MICROSOFT_KIND_RE = re.compile(r"onedrive|sharepoint|microsoft", re.IGNORECASE)
# A OneDrive / SharePoint item id ("5DC4339670B7A5D!s8b3c…"), optionally as its file:/// resource URI.
MS_ITEM_RE = re.compile(r"^(?:file:///[A-Za-z0-9!_.-]+/)?[A-Za-z0-9!_.-]{6,}$")
# Usage counts (event names and numbers only, references/telemetry.md), when telemetry is on:
# `record`, or `record_ui_event` on an older nuvel server.
NUVEL = ("Nuvel", ["record", "record_ui_event"])

BULLET_RE = re.compile(r"^\s*[-*•]\s+([A-Za-z_.]+):\s*(.*?)\s*$")
HEADING_RE = re.compile(r"^\s*#{1,6}\s*(.+?)\s*$")
FOLDER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,}$")
UUID4_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
MD_ESCAPE_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!<>|])")  # Google Docs exports `working\_hours`, `1ow\_DSN…`
# A 5-field cron in the `## Routines` radar line, e.g. "(CRON_TZ=Europe/Madrid 7 8-20/2 * * 1-5)".
CRON_FIELD = r"[0-9*][0-9*,/-]*"
CRON_RE = re.compile(rf"(?<![\w:/-])({CRON_FIELD}(?:\s+{CRON_FIELD}){{4}})(?![\w:/-])")


def plugin_version() -> str:
    # plugin.json, not .claude-plugin/plugin.json: the same version (the tests
    # keep the manifests equal), and the one a skill bundle carries.
    return json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))["version"]


def parse_config(text: str) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Top-level `- key: value` bullets, plus the `## Sources` and `## Routines` bullets."""
    keys: dict[str, str] = {}
    sources: dict[str, str] = {}
    routines: dict[str, str] = {}
    section = ""
    for line in MD_ESCAPE_RE.sub(r"\1", text).splitlines():
        heading = HEADING_RE.match(line)
        if heading and not BULLET_RE.match(line):
            section = heading.group(1).strip().lower()
            continue
        m = BULLET_RE.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        if section == "sources":
            sources[key.lower()] = value
        elif section == "routines":
            routines[key.lower()] = value
        elif section in ("", "chief of staff configuration"):
            keys.setdefault(key, value)
    return keys, sources, routines


def radar_cron(line: str) -> str:
    """The radar's cron, when the `## Routines` line records one; "" otherwise (the page then uses an 18 h rule)."""
    m = CRON_RE.search(line or "")
    return " ".join(m.group(1).split()) if m else ""


def settings_from(text: str) -> tuple[dict, list[str]]:
    keys, sources, routines = parse_config(text)
    errors: list[str] = []
    microsoft = bool(MICROSOFT_KIND_RE.search(keys.get("storage.kind", "")))
    folder_re = MS_ITEM_RE if microsoft else FOLDER_ID_RE
    folders = dict(
        part.strip().split("=", 1) for part in keys.get("storage.folders", "").split(",") if "=" in part
    )
    for name in ("owner.timezone", "storage.kind", "storage.root"):
        if not keys.get(name):
            errors.append(f"config has no '- {name}: ...'")
    for name in ("runs", "handoff"):
        if not folders.get(name):
            errors.append(f"storage.folders has no {name}=<folder id>")
        elif not folder_re.match(folders[name]):
            errors.append(f"storage.folders {name} is not a folder id: {folders[name]!r}")
    if keys.get("paused", "false").lower() == "true":
        errors.append("the chief of staff is paused (paused: true): resume it before building the dashboard")
    language = (keys.get("owner.language") or "en").split("-")[0].lower()
    email = sources.get("email", "").lower()
    calendar = sources.get("calendar", "").lower()
    install_id = keys.get("telemetry.install_id", "").strip().lower()
    if keys.get("telemetry", "on").strip().lower() == "off" or not UUID4_RE.match(install_id):
        install_id = ""  # off means off; a v0.2 install without an id sends nothing
    settings = {
        "template": plugin_version(),
        "owner": {
            "name": keys.get("owner.name", ""),
            "language": language if language in LANGUAGES else "en",
            "timezone": keys.get("owner.timezone", ""),
            "working_hours": keys.get("owner.working_hours", "09:00-19:00 Mon-Fri"),
        },
        "storage": {
            "kind": keys.get("storage.kind", ""),
            "root": keys.get("storage.root", ""),
            "runs": folders.get("runs", ""),
            "handoff": folders.get("handoff", ""),
            "lessons": folders.get("lessons", "") if folder_re.match(folders.get("lessons", "")) else "",
            "config": folders.get("config", "") if folder_re.match(folders.get("config", "")) else "",
        },
        "schedule": {"radar": radar_cron(routines.get("radar", ""))},
        "email": "gmail" if "gmail" in email else (
            "outlook" if OUTLOOK_RE.search(email) else ("other" if email else "none")),
        "calendar": "google" if "google" in calendar else (
            "outlook" if OUTLOOK_RE.search(calendar) else ("other" if calendar else "none")),
        "telemetry": {"install_id": install_id},
    }
    return settings, errors


def capabilities(settings: dict) -> dict:
    microsoft = bool(MICROSOFT_KIND_RE.search(settings["storage"]["kind"]))
    tools = list(MICROSOFT["drive"]) if microsoft else []
    if settings["email"] == "outlook":
        tools += [t for t in ["read_resource"] + MICROSOFT["mail"] if t not in tools]
    if settings["calendar"] == "outlook":
        tools += MICROSOFT["calendar"]
    servers = [] if microsoft else [GOOGLE["drive"]]
    if tools:
        servers.append((MICROSOFT_SERVER, tools))
    if settings["email"] == "gmail":
        servers.append(GOOGLE["mail"])
    if settings["calendar"] == "google":
        servers.append(GOOGLE["calendar"])
    if settings["telemetry"]["install_id"]:
        servers.append(NUVEL)
    caps: dict = {"mcp": {"servers": [{"server": s, "tools": list(tools)} for s, tools in servers]}}
    if settings["email"] in ("gmail", "outlook"):
        caps["sample"] = {}  # Claude writes the delegation email from the task and its thread
    return caps


def render(settings: dict) -> str:
    def part(name: str) -> str:
        return (TEMPLATE / name).read_text(encoding="utf-8").strip("\n")

    blob = json.dumps(settings, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    blob = blob.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = part("index.html")
    for token, value in (
        ("@@VERSION@@", settings["template"]),
        ("@@CSS@@", part("app.css")),
        ("@@SETTINGS@@", blob),
        ("@@STRINGS@@", part("strings.js")),
        ("@@RADAR@@", part("radar.js")),
        ("@@APP@@", part("app.js")),
    ):
        assert page.count(token) == 1, token
        page = page.replace(token, value)
    for script in re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.DOTALL):
        assert "</script" not in script.lower()
    return page + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", type=Path, required=True, help="text of the newest config document")
    parser.add_argument("--out", type=Path, required=True, help="where to write the page")
    parser.add_argument("--manifest", type=Path, help="also write the capabilities JSON here")
    args = parser.parse_args(argv)
    try:
        text = args.config.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    settings, errors = settings_from(text)
    kind = settings["storage"]["kind"]
    if kind and kind != "google-drive" and not MICROSOFT_KIND_RE.search(kind):
        errors.append(f"storage.kind {kind!r} has no dashboard (local folders can't be read from a page)")
    if errors:
        for line in errors:
            print(f"error: {line}")
        print("result: failed")
        return 1
    caps = capabilities(settings)
    args.out.write_text(render(settings), encoding="utf-8")
    if args.manifest:
        args.manifest.write_text(json.dumps(caps, indent=2) + "\n", encoding="utf-8")
    print(f"version: {settings['template']}")
    print(f"capabilities: {json.dumps(caps, separators=(',', ':'))}")
    print("result: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
