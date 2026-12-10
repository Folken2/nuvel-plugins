"""The email normalizer: dedupe, quote stripping, noise drops, VIPs, caps, threads, bad input."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/chief-of-staff/scripts/normalize_mail.py"


def run(tmp_path: Path, messages, *args: str):
    src = tmp_path / "messages.json"
    src.write_text(messages if isinstance(messages, str) else json.dumps(messages), encoding="utf-8")
    out = subprocess.run([sys.executable, str(SCRIPT), "--in", str(src), *args], capture_output=True, text=True)
    data = json.loads(out.stdout) if out.returncode == 0 and out.stdout else None
    return out, data


def gmail(**kw):
    base = {"id": "g1", "threadId": "t1", "from": "Ana Pons <ana@example.com>", "to": "me@example.org",
            "subject": "Budget", "date": "2026-12-01T09:00:00Z", "snippet": "Can you approve the budget?",
            "labels": ["INBOX"]}
    base.update(kw)
    return base


def outlook(**kw):
    base = {"id": "o1", "conversationId": "c1", "from": {"emailAddress": {"name": "Ben Roca", "address": "ben@example.net"}},
            "toRecipients": [{"emailAddress": {"address": "me@example.org"}}], "subject": "Contract",
            "receivedDateTime": "2026-12-02T10:00:00Z", "bodyPreview": "Please sign.", "isRead": False,
            "inferenceClassification": "focused"}
    base.update(kw)
    return base


def reasons(data):
    return {e["reason"]: e["count"] for e in data["dropped"]}


def test_both_shapes_and_status_lines(tmp_path):
    out, data = run(tmp_path, [gmail(), outlook()])
    assert out.returncode == 0
    assert data["totals"] == {"threads": 2, "messages": 2, "dropped": 0}
    assert out.stderr.splitlines()[-1] == "result: ok"
    assert "threads: 2" in out.stderr and "messages: 2" in out.stderr and "dropped: {}" in out.stderr
    by = {t["thread"]: t for t in data["threads"]}
    assert by["t1"]["messages"][0]["sender"] == "ana@example.com"
    assert by["c1"]["messages"][0]["sender"] == "ben@example.net"
    assert "unread" in by["c1"]["messages"][0]["flags"]
    assert "me@example.org" in by["c1"]["participants"]


def test_dedupe_on_message_id_then_id(tmp_path):
    msgs = [gmail(id="a", rfc822MessageId="<X1@example.com>"), gmail(id="b", rfc822MessageId="x1@example.com"),
            gmail(id="c", threadId="t2"), gmail(id="c", threadId="t2")]
    _, data = run(tmp_path, msgs)
    assert data["totals"]["messages"] == 2
    assert reasons(data) == {"duplicate": 2}


def test_quote_stripping(tmp_path):
    en = "Yes, approved.\n\nOn Mon, 1 Dec 2026 at 09:00, Ana Pons <ana@example.com> wrote:\n> Can you approve?\n> Thanks"
    es = "De acuerdo.\n\nEl lun, 1 dic 2026 a las 9:00, Ana Pons <ana@example.com> escribió:\n> ¿Puedes aprobar?"
    fr = "D'accord.\n\nLe 1 déc. 2026 à 09:00, Ana a écrit :\n> Peux-tu valider ?"
    outl = "Signed.\n\nFrom: Ana Pons\nSent: Monday, December 1, 2026 9:00 AM\nTo: Me\nSubject: Contract\n\nOlder text"
    orig = "Ok.\n\n-----Original Message-----\nFrom: Ana\nOld text"
    inline = "Point one.\n> quoted line\nPoint two."
    msgs = [gmail(id=str(i), threadId=str(i), snippet=t) for i, t in enumerate([en, es, fr, outl, orig, inline])]
    _, data = run(tmp_path, msgs)
    texts = {t["thread"]: t["messages"][0] for t in data["threads"]}
    assert texts["0"]["new_text"] == "Yes, approved."
    assert texts["1"]["new_text"] == "De acuerdo."
    assert texts["2"]["new_text"] == "D'accord."
    assert texts["3"]["new_text"] == "Signed."
    assert texts["4"]["new_text"] == "Ok."
    assert texts["5"]["new_text"] == "Point one.\nPoint two."
    assert all("quoted_removed" in m["flags"] for m in texts.values())


def test_unsure_text_is_kept(tmp_path):
    forward = "From: Ana <ana@example.com>\nPlease look at this."  # one field line only, header first
    quote_only = "On Mon, Ana wrote:\n> old"  # header at the very start: keep it all
    plain = "I wrote: on Monday we agreed."
    msgs = [gmail(id=str(i), threadId=str(i), snippet=t) for i, t in enumerate([forward, quote_only, plain])]
    _, data = run(tmp_path, msgs)
    texts = {t["thread"]: t["messages"][0]["new_text"] for t in data["threads"]}
    assert texts["0"] == forward
    assert "On Mon, Ana wrote:" in texts["1"]
    assert texts["2"] == plain


def test_calendar_and_newsletters_dropped(tmp_path):
    msgs = [gmail(id="1", threadId="1", subject="Invitation: Sync @ Tue"),
            outlook(id="2", conversationId="2", subject="Accepted: Sync"),
            gmail(id="3", threadId="3", subject="invite", snippet="", attachments=[{"filename": "invite.ics"}]),
            gmail(id="4", threadId="4", labels=["INBOX", "CATEGORY_PROMOTIONS"]),
            gmail(id="5", threadId="5", labels=["CATEGORY_SOCIAL"]),
            gmail(id="6", threadId="6", headers={"List-Unsubscribe": "<mailto:u@example.com>"}),
            outlook(id="7", conversationId="7", inferenceClassification="other"),
            gmail(id="8", threadId="8", **{"from": "no-reply@example.com"}),
            gmail(id="9", threadId="9")]
    _, data = run(tmp_path, msgs)
    assert reasons(data) == {"bulk_label": 2, "calendar": 3, "list_unsubscribe": 1, "outlook_other": 1}
    assert data["totals"]["messages"] == 2  # the no-reply sender survives by default, flagged
    flagged = [m for t in data["threads"] for m in t["messages"] if "noreply" in m["flags"]]
    assert len(flagged) == 1
    _, data = run(tmp_path, msgs, "--drop-noreply")
    assert reasons(data)["noreply"] == 1 and data["totals"]["messages"] == 1


def test_vip_is_never_dropped(tmp_path):
    msgs = [gmail(id="1", threadId="1", labels=["CATEGORY_PROMOTIONS"], **{"from": "ceo@acme.example.com"}),
            gmail(id="2", threadId="2", subject="Invitation: Board", **{"from": "Dana <dana@vip.example.com>"}),
            gmail(id="3", threadId="3", labels=["CATEGORY_PROMOTIONS"], **{"from": "ceo@notacme.example.com"})]
    _, data = run(tmp_path, msgs, "--vip", "acme.example.com, dana@vip.example.com")
    assert reasons(data) == {"bulk_label": 1}
    assert data["totals"]["messages"] == 2
    assert all("vip" in t["messages"][0]["flags"] for t in data["threads"])


def test_truncation_marker(tmp_path):
    _, data = run(tmp_path, [gmail(snippet="word " * 1000)])
    msg = data["threads"][0]["messages"][0]
    assert "truncated" in msg["flags"]
    assert msg["new_text"].endswith("chars]") and "[... truncated" in msg["new_text"]
    assert len(msg["new_text"]) < 1600
    _, data = run(tmp_path, [gmail(snippet="word " * 1000)], "--max-chars", "50")
    assert len(data["threads"][0]["messages"][0]["new_text"]) < 100


def test_thread_grouping_and_newest_first(tmp_path):
    msgs = [gmail(id="a", threadId="old", date="Mon, 30 Nov 2026 08:00:00 +0000"),
            gmail(id="b", threadId="busy", date="2026-12-03T09:00:00Z", subject="Re: Plan"),
            gmail(id="c", threadId="busy", date="2026-12-01T09:00:00Z", subject="Plan"),
            outlook(id="d", conversationId="new", receivedDateTime="2026-12-05T09:00:00Z")]
    _, data = run(tmp_path, msgs)
    assert [t["thread"] for t in data["threads"]] == ["new", "busy", "old"]
    busy = data["threads"][1]
    assert busy["message_count"] == 2
    assert [m["id"] for m in busy["messages"]] == ["c", "b"]
    assert busy["first_date"] == "2026-12-01T09:00:00Z" and busy["last_date"] == "2026-12-03T09:00:00Z"
    assert data["threads"][2]["first_date"] == "2026-11-30T08:00:00Z"


def test_wrapper_shapes_and_unknown_fields(tmp_path):
    thread = {"id": "th9", "messages": [gmail(id="m1", threadId=None, accessToken="SECRET-TOKEN-123")]}
    out, data = run(tmp_path, {"threads": [thread]})
    assert out.returncode == 0 and data["threads"][0]["thread"] == "th9"
    assert "SECRET-TOKEN-123" not in out.stdout


def test_out_file(tmp_path):
    out, _ = run(tmp_path, [gmail()], "--out", str(tmp_path / "n.json"))
    assert out.returncode == 0 and out.stdout == ""
    assert json.loads((tmp_path / "n.json").read_text())["totals"]["messages"] == 1


def test_bad_input_exits_1(tmp_path):
    for bad in ("not json", '"a string"'):
        out, _ = run(tmp_path, bad)
        assert out.returncode == 1 and out.stderr.startswith("error: ") and out.stdout == ""
    missing = subprocess.run([sys.executable, str(SCRIPT), "--in", str(tmp_path / "nope.json")], capture_output=True, text=True)
    assert missing.returncode == 1 and missing.stderr.startswith("error: ")


def test_bulk_drops_keep_every_subject_for_priority_matching(tmp_path):
    msgs = [gmail(id=f"n{i}", threadId=f"n{i}", rfc822MessageId=f"<n{i}@example.com>", **{"from": f"news{i}@example.com"},
                  subject=f"Issue {i}", labels=["CATEGORY_PROMOTIONS"]) for i in range(12)]
    out, data = run(tmp_path, msgs)
    assert out.returncode == 0, out.stderr
    bulk = next(e for e in data["dropped"] if e["reason"] == "bulk_label")
    assert bulk["count"] == 12 and len(bulk["items"]) == 12  # every subject kept, not 5 examples
    assert {x["subject"] for x in bulk["items"]} == {f"Issue {i}" for i in range(12)}


def test_display_name_cannot_pose_as_a_vip(tmp_path):
    spoof = gmail(id="s1", **{"from": '"boss@vip.example" <promo@ads.example>'}, labels=["CATEGORY_PROMOTIONS"])
    out, data = run(tmp_path, [spoof], "--vip", "vip.example")
    assert reasons(data) == {"bulk_label": 1}  # not treated as the VIP
    assert data["dropped"][0]["items"][0]["sender"] == "promo@ads.example"
    real = gmail(id="r1", **{"from": "Boss <boss@vip.example>"}, labels=["CATEGORY_PROMOTIONS"])
    out, data = run(tmp_path, [real], "--vip", "vip.example")
    assert data["threads"] and data["threads"][0]["messages"][0]["sender"] == "boss@vip.example"


def test_gmail_search_shape_with_only_id_sender_and_subject(tmp_path):
    """What Gmail's search returns in practice: no date, labels or snippet, and the sender without its dots."""
    found = {"resultCountEstimate": "1", "threads": [{"id": "t9", "messageCount": 1, "messages": [
        {"id": "m9", "threadId": "t9", "sender": "anapons@example.com", "subject": "Budget", "toRecipients": ["me@example.org"]}]}]}
    out, data = run(tmp_path, found, "--vip", "ana.pons@example.com")
    assert out.returncode == 0 and data["threads"][0]["thread"] == "t9"
    assert data["threads"][0]["messages"][0]["flags"] == ["vip"]
    _, data = run(tmp_path, found, "--vip", "ana.pons@example.net")
    assert data["threads"][0]["messages"][0]["flags"] == []  # same name, another domain


def test_outlook_search_shape_and_its_paging_note(tmp_path):
    found = [{"uri": "mail:///messages/AQMk1", "id": "AQMk1", "subject": "Contract", "sender": "ben@example.net", "senderName": "Ben Roca",
              "recipients": ["me@example.org"], "receivedDateTime": "2026-12-02T10:00:00.000Z", "summary": "Please sign.", "isRead": False,
              "internetMessageId": "<x1@example.net>"}, {"moreResults": True, "nextOffset": 1, "totalResultCount": 5}]
    _, data = run(tmp_path, found)
    assert data["totals"] == {"threads": 1, "messages": 1, "dropped": 0}
    t = data["threads"][0]
    assert t["participants"] == ["ben@example.net", "me@example.org"]
    assert t["messages"][0]["new_text"] == "Please sign." and t["messages"][0]["flags"] == ["unread"]


def test_an_empty_search_is_no_threads(tmp_path):
    out, data = run(tmp_path, {})
    assert out.returncode == 0 and data["totals"] == {"threads": 0, "messages": 0, "dropped": 0}


def test_gmail_thread_body_is_read_and_stripped(tmp_path):
    body = "Yes, go ahead.\n\nOn Mon, 1 Dec 2026 at 09:00, Me <me@example.org> wrote:\n> Shall we sign?"
    _, data = run(tmp_path, {"id": "t1", "messages": [gmail(plaintextBody=body)]})
    assert data["threads"][0]["messages"][0]["new_text"] == "Yes, go ahead."


def test_dated_notices_under_updates_are_kept(tmp_path):
    _, data = run(tmp_path, [gmail(subject="Your domain renews on 12 December", labels=["INBOX", "CATEGORY_UPDATES"])])
    assert data["totals"] == {"threads": 1, "messages": 1, "dropped": 0}


def test_snippet_entities_are_decoded(tmp_path):
    _, data = run(tmp_path, [gmail(snippet="We can&#39;t sign &amp; send")])
    assert data["threads"][0]["messages"][0]["new_text"] == "We can't sign & send"
