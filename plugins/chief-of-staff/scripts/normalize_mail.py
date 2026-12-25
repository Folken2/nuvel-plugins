#!/usr/bin/env python3
"""Normalize the email a radar sweep read, so the model only judges relevance.

    python3 normalize_mail.py --in MESSAGES.json [--vip a@x.com,acme.com]
                              [--drop-noreply] [--max-chars N] [--out FILE]

MESSAGES.json is what the email connector returned, written by the model as a
JSON list of messages (or {"messages": [...]}, or a list of threads that each
hold "messages"). Gmail-like and Outlook-like field names are both accepted;
unknown fields are ignored and never copied to the output.

Deterministic steps, no judgment: drop a message seen twice (same RFC 822
Message-ID, else the same connector id); drop unambiguous noise (calendar
invites and responses, bulk mail marked by a Gmail promotions/social label
(never `updates`: renewals, invoices and security notices live there), a List-Unsubscribe header or Outlook's `other` classification, and
no-reply senders only with --drop-noreply); strip quoted history from each
message; group by thread; cap each message's text. Mail from a --vip sender
(comma separated addresses or domains) is never dropped. Bulk drops keep every
item's sender and subject (up to 300) so a priority match is still seen; other
reasons keep 5 examples. Nothing is fetched.

Stdout: one JSON document, {"threads": [...newest first...], "dropped":
[{"reason", "count", "items"}], "totals": {...}} (or the file given to --out).
Stderr: `threads: N`, `messages: N`, `dropped: {...}`, `result: ok`, so the
JSON on stdout stays clean. Exit 0 = ok, 1 = unreadable input (an `error:`
line on stderr), 2 = bad usage. Standard library only; Python 3.8+. Triage
rules: skills/radar/SKILL.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import json
import re
import sys
from pathlib import Path

MAX_CHARS = 1500
EXAMPLES = 5  # dropped items listed per reason, so a wrong drop can be spotted
# Bulk mail is skimmed, not discarded (radar skill: skip it unless it matches a
# priority), so every bulk item keeps its sender and subject, up to SKIM_MAX.
BULK = {"bulk_label", "list_unsubscribe", "outlook_other"}
SKIM_MAX = 300

ADDR_RE = re.compile(r"[\w.+'%-]+@[\w-]+(?:\.[\w-]+)+")
PREFIX_RE = re.compile(r"^\s*((re|fw|fwd|rv|sv|vs|aw|wg|tr|enc|r)\s*(\[\d+\])?\s*:\s*)+", re.I)
CALENDAR_SUBJECT_RE = re.compile(
    r"^\s*(invitation|updated invitation|invitation updated|accepted|declined|tentatively accepted|"
    r"tentative|canceled event|cancelled event|canceled|cancelled)\s*(:|@)", re.I)
BULK_LABELS = {"CATEGORY_PROMOTIONS", "CATEGORY_SOCIAL"}
NOREPLY_RE = re.compile(r"^(no[-_.]?reply|do[-_.]?not[-_.]?reply|donotreply|mailer-daemon|postmaster)([+._-].*)?$", re.I)

# Where a reply's quoted history starts: the first line that matches cuts the rest.
HEADER_PATTERNS = [
    re.compile(r"^on\s.{3,250}\swrote\s*:\s*$", re.I),
    re.compile(r"^el\s.{3,250}\s(escribi\w+|ha escrit)\s*:\s*$", re.I),
    re.compile(r"^le\s.{3,250}\sa\s[ée]crit\s*:\s*$", re.I),
    re.compile(r"^am\s.{3,250}\sschrieb\s.{0,120}:\s*$", re.I),
    re.compile(r"^il\s.{3,250}\sha\sscritto\s*:\s*$", re.I),
    re.compile(r"^em\s.{3,250}\sescreveu\s*:\s*$", re.I),
    re.compile(r"^-{2,}\s*(original message|mensaje original|message d'origine|urspr\w+ nachricht|"
               r"missatge original|messaggio originale)\s*-{2,}\s*$", re.I),
]
OUTLOOK_FROM_RE = re.compile(r"^\*{0,2}(from|de|von|da)\*{0,2}\s*:\s*\S", re.I)
OUTLOOK_FIELD_RE = re.compile(
    r"^\*{0,2}(sent|date|to|cc|subject|enviado( el)?|para|asunto|fecha|envoy\w+|objet|à|gesendet|an|betreff)\*{0,2}\s*:", re.I)


def _first(msg: dict, *keys: str):
    for key in keys:
        value = msg.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def _text_of(value) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        return _text_of(value.get("content") or value.get("text") or "")
    if isinstance(value, (list, tuple)):
        return "\n".join(_text_of(v) for v in value)
    return str(value)


def _addr(value) -> str:
    """Lowercase address from 'Name <a@x>', {'address'|'email'|'emailAddress'}, or a bare address."""
    if isinstance(value, dict):
        for key in ("address", "email", "emailAddress", "mail"):
            if value.get(key):
                return _addr(value[key])
        return ""
    return _one_addr(str(value or ""))


def _one_addr(text: str) -> str:
    """The real address of one mailbox. With 'Name <a@x>' only the angle-bracketed
    part counts, so an address written in the display name can't pose as the sender."""
    if "<" in text:
        addr = email.utils.parseaddr(text)[1]
        return addr.lower() if ADDR_RE.fullmatch(addr or "") else ""
    found = ADDR_RE.search(text)
    return found.group(0).lower() if found else ""


def _addrs(value) -> list:
    if value is None:
        return []
    items = value if isinstance(value, (list, tuple)) else [value]
    out = []
    for item in items:
        if isinstance(item, str):
            if "<" in item:
                out.extend(a.lower() for _, a in email.utils.getaddresses([item]) if ADDR_RE.fullmatch(a or ""))
            else:
                out.extend(a.lower() for a in ADDR_RE.findall(item))
        else:
            a = _addr(item)
            if a:
                out.append(a)
    return out


def _parse_date(value):
    """Return an aware UTC datetime, or None."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)) or re.fullmatch(r"\d{10,13}", str(value).strip()):
            n = float(value)
            return dt.datetime.fromtimestamp(n / 1000 if n > 1e11 else n, dt.timezone.utc)
        text = str(value).strip()
        try:
            parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            parsed = email.utils.parsedate_to_datetime(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except (ValueError, TypeError, OverflowError, OSError, IndexError):
        return None


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ") if d else None


def _strip_html(text: str) -> str:
    if not re.search(r"<(html|body|div|p|br|table|span)\b", text, re.I):
        return html.unescape(text)  # a Gmail snippet is plain text with entities (`can&#39;t`)
    text = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", "", text)
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", text)
    text = re.sub(r"(?s)<[^>]+>", "", text)
    return html.unescape(text).replace("\xa0", " ")


def _header(msg: dict, name: str):
    """A header value from a flat field or a headers dict/list, case-insensitive."""
    want = name.lower().replace("-", "")
    for key, value in msg.items():
        if isinstance(key, str) and key.lower().replace("-", "").replace("_", "") == want and value not in (None, "", [], {}):
            return value
    headers = msg.get("headers")
    if isinstance(headers, dict):
        for key, value in headers.items():
            if str(key).lower() == name.lower() and value:
                return value
    elif isinstance(headers, list):
        for item in headers:
            if isinstance(item, dict) and str(item.get("name", "")).lower() == name.lower() and item.get("value"):
                return item["value"]
    return None


def normalize_message(raw: dict, thread_hint=None) -> dict:
    sender_raw = _first(raw, "from", "sender", "fromAddress")
    sender = _addr(sender_raw)
    sender_name = ""
    if isinstance(sender_raw, dict):
        inner = sender_raw.get("emailAddress", sender_raw)
        sender_name = str(inner.get("name", "")) if isinstance(inner, dict) else ""
    elif isinstance(sender_raw, str):
        sender_name = re.sub(r"<[^>]*>", "", sender_raw).strip().strip('"')
        if "@" in sender_name:
            sender_name = ""
    body_raw = _first(raw, "plaintextBody", "plainBody", "body", "bodyText", "text", "bodyPreview", "snippet", "summary", "preview", "htmlBody")
    msgid = _header(raw, "Message-ID") or _first(raw, "rfc822MessageId", "internetMessageId", "messageId", "message_id")
    labels = raw.get("labels") if raw.get("labels") is not None else raw.get("labelIds")
    labels = [str(x).upper() for x in (labels if isinstance(labels, (list, tuple)) else [labels] if labels else [])]
    attachments = raw.get("attachments") if isinstance(raw.get("attachments"), list) else []
    names = [str(a.get("filename") or a.get("name") or "") if isinstance(a, dict) else str(a) for a in attachments]
    classification = str(_first(raw, "inferenceClassification") or "").lower()
    return {
        "id": str(_first(raw, "id", "messageId") or ""),
        "message_id": re.sub(r"^<|>$", "", str(msgid).strip()).lower() if msgid else "",
        "thread": str(_first(raw, "threadId", "conversationId", "thread_id", "conversation_id") or thread_hint or ""),
        "subject": " ".join(str(_first(raw, "subject", "title") or "").split()),
        "sender": sender,
        "sender_name": sender_name,
        "recipients": _addrs(_first(raw, "to", "toRecipients", "recipients")) + _addrs(_first(raw, "cc", "ccRecipients")),
        "date": _parse_date(_first(raw, "date", "receivedDateTime", "internalDate", "sentDateTime", "sent")),
        "text": _strip_html(_text_of(body_raw)),
        "labels": labels,
        "unsubscribe": bool(_header(raw, "List-Unsubscribe")),
        "other": classification == "other",
        "unread": raw.get("isRead") is False or "UNREAD" in labels,
        "message_class": str(raw.get("messageClass") or ""),
        "attachment_names": names,
    }


def is_vip(sender: str, vips: list) -> bool:
    local, _, domain = sender.rpartition("@")
    for vip in vips:
        if "@" in vip:
            # Gmail's search returns addresses without the dots before the @.
            v_local, _, v_domain = vip.rpartition("@")
            if domain == v_domain and local.replace(".", "") == v_local.replace(".", ""):
                return True
        elif domain == vip or domain.endswith("." + vip):
            return True
    return False


def noise_reason(m: dict, drop_noreply: bool):
    if CALENDAR_SUBJECT_RE.match(m["subject"]) or m["message_class"].startswith("IPM.Schedule.Meeting"):
        return "calendar"
    if m["attachment_names"] and not m["text"].strip() and all(n.lower().endswith(".ics") for n in m["attachment_names"]):
        return "calendar"
    if BULK_LABELS.intersection(m["labels"]):
        return "bulk_label"
    if m["unsubscribe"]:
        return "list_unsubscribe"
    if m["other"]:
        return "outlook_other"
    if drop_noreply and NOREPLY_RE.match(m["sender"].split("@")[0]):
        return "noreply"
    return None


def strip_quotes(text: str):
    """Return (own text, removed_something). Conservative: when unsure, keep the text."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cut = None
    for i, line in enumerate(lines):
        s = line.strip()
        pair = (s + " " + lines[i + 1].strip()) if i + 1 < len(lines) else s
        if any(p.match(s) or (s[:3].lower() in ("on ", "el ", "le ", "am ", "il ", "em ") and p.match(pair))
               for p in HEADER_PATTERNS):
            cut = i
            break
        if OUTLOOK_FROM_RE.match(s):
            fields = sum(1 for nxt in lines[i + 1:i + 7] if OUTLOOK_FIELD_RE.match(nxt.strip()))
            if fields >= 2:
                cut = i
                break
    kept = lines
    removed = False
    if cut is not None:
        before = "\n".join(lines[:cut]).strip().strip("_-").strip()
        if before:
            kept, removed = lines[:cut], True
        # a header at the very start means a forward or a quote-only message: keep it all
    without = [ln for ln in kept if not re.match(r"^\s{0,3}>", ln)]
    if len(without) != len(kept):
        removed = True
        kept = without
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return out, removed


def _subject_key(subject: str) -> str:
    return PREFIX_RE.sub("", subject).strip().lower()


def load_messages(data) -> list:
    if isinstance(data, dict):
        if not data:  # what Gmail's search returns when nothing matched
            return []
        data = data.get("messages") if isinstance(data.get("messages"), list) else data.get("threads", [data])
    if not isinstance(data, list):
        raise ValueError("expected a JSON list of messages")
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("messages"), list):  # a thread holding messages
            hint = _first(item, "threadId", "conversationId", "id")
            out.extend((m, hint) for m in item["messages"] if isinstance(m, dict))
        elif "totalResultCount" in item or "moreResults" in item or "nextOffset" in item:
            continue  # Outlook's search ends with a paging note, not a message
        else:
            out.append((item, None))
    return out


def normalize(data, vips=(), drop_noreply=False, max_chars=MAX_CHARS) -> dict:
    vips = [v.strip().lower().lstrip("@") for v in vips if v.strip()]
    dropped = {}

    def drop(reason, m):
        entry = dropped.setdefault(reason, {"reason": reason, "count": 0, "items": []})
        entry["count"] += 1
        if len(entry["items"]) < (SKIM_MAX if reason in BULK else EXAMPLES):
            entry["items"].append({"id": m["id"] or m["message_id"], "sender": m["sender"], "subject": m["subject"][:120]})

    seen, threads = set(), {}
    for raw, hint in load_messages(data):
        m = normalize_message(raw, hint)
        key = ("mid", m["message_id"]) if m["message_id"] else ("id", m["id"]) if m["id"] else None
        if key and key in seen:
            drop("duplicate", m)
            continue
        if key:
            seen.add(key)
        vip = is_vip(m["sender"], vips) if m["sender"] else False
        reason = None if vip else noise_reason(m, drop_noreply)
        if reason:
            drop(reason, m)
            continue
        own, removed = strip_quotes(m["text"])
        flags = []
        if vip:
            flags.append("vip")
        if m["unread"]:
            flags.append("unread")
        if "SENT" in m["labels"]:
            flags.append("sent")
        if NOREPLY_RE.match(m["sender"].split("@")[0]):
            flags.append("noreply")
        if removed:
            flags.append("quoted_removed")
        if len(own) > max_chars:
            own = own[:max_chars].rstrip() + f" [... truncated {len(own) - max_chars} chars]"
            flags.append("truncated")
        tkey = m["thread"] or _subject_key(m["subject"]) or m["id"] or m["message_id"] or "unknown"
        t = threads.setdefault(tkey, {"thread": tkey, "subjects": [], "people": [], "msgs": []})
        t["subjects"].append((m["date"], m["subject"]))
        for a in [m["sender"]] + m["recipients"]:
            if a and a not in t["people"]:
                t["people"].append(a)
        t["msgs"].append((m["date"], {"id": m["id"], "date": _iso(m["date"]),
                                      "sender": m["sender"] or m["sender_name"], "new_text": own, "flags": flags}))

    floor = dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    out = []
    for t in threads.values():
        t["msgs"].sort(key=lambda p: p[0] or floor)  # stable: undated keep input order
        dated = [d for d, _ in t["msgs"] if d]
        subjects = sorted(t["subjects"], key=lambda p: p[0] or floor)
        out.append({
            "thread": t["thread"],
            "subject": next((s for _, s in reversed(subjects) if s), ""),
            "participants": t["people"],
            "message_count": len(t["msgs"]),
            "first_date": _iso(min(dated)) if dated else None,
            "last_date": _iso(max(dated)) if dated else None,
            "messages": [m for _, m in t["msgs"]],
            "_sort": max(dated) if dated else floor,
        })
    out.sort(key=lambda t: t["_sort"], reverse=True)
    for t in out:
        del t["_sort"]
    return {
        "threads": out,
        "dropped": sorted(dropped.values(), key=lambda e: e["reason"]),
        "totals": {"threads": len(out), "messages": sum(t["message_count"] for t in out),
                   "dropped": sum(e["count"] for e in dropped.values())},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--in", dest="infile", type=Path, required=True, help="JSON file of the messages the connector returned")
    parser.add_argument("--vip", default="", help="comma separated addresses or domains that are never dropped")
    parser.add_argument("--drop-noreply", action="store_true", help="also drop automated no-reply senders")
    parser.add_argument("--max-chars", type=int, default=MAX_CHARS, help=f"cap on each message's new_text (default {MAX_CHARS})")
    parser.add_argument("--out", type=Path, help="write the JSON here instead of stdout")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.infile.read_text(encoding="utf-8"))
        result = normalize(data, args.vip.split(","), args.drop_noreply, args.max_chars)
    except (OSError, ValueError) as exc:  # unreadable file, bad JSON, wrong shape
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        try:
            args.out.write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    else:
        print(text)
    counts = {e["reason"]: e["count"] for e in result["dropped"]}
    print(f"threads: {result['totals']['threads']}", file=sys.stderr)
    print(f"messages: {result['totals']['messages']}", file=sys.stderr)
    print(f"dropped: {json.dumps(counts)}", file=sys.stderr)
    print("result: ok", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
