"""The dashboard is always built the same way: template + settings from config."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COS = ROOT / "plugins/chief-of-staff"
BUILD = COS / "scripts/build_dashboard.py"
TEMPLATE = COS / "templates/dashboard"
FIX = ROOT / "tests/fixtures/dashboard"
NODE = shutil.which("node")

EXPECTED_CAPS = {"mcp": {"servers": [
    {"server": "Google Drive", "tools": ["search_files", "read_file_content", "create_file"]},
    {"server": "Gmail", "tools": ["get_thread", "create_draft", "search_threads", "forward", "send_message",
                                  "unlabel_thread", "label_thread", "list_drafts"]},
    {"server": "Google Calendar", "tools": ["list_events", "create_event"]},
]}, "sample": {}}


def build(config: Path, tmp: Path, name: str = "page") -> tuple[int, str, Path, Path]:
    out, caps = tmp / f"{name}.html", tmp / f"{name}.json"
    res = subprocess.run([sys.executable, str(BUILD), "--config", str(config), "--out", str(out), "--manifest", str(caps)],
                         capture_output=True, text=True)
    return res.returncode, res.stdout, out, caps


def settings_of(page: str) -> dict:
    m = re.search(r'<script type="application/json" id="cos-settings">(.*?)</script>', page, flags=re.DOTALL)
    assert m
    return json.loads(m.group(1))


def test_google_build(tmp_path: Path) -> None:
    code, out, page, caps = build(FIX / "config-google.md", tmp_path)
    assert code == 0, out
    assert json.loads(caps.read_text()) == EXPECTED_CAPS
    assert f"capabilities: {json.dumps(EXPECTED_CAPS, separators=(',', ':'))}" in out
    html = page.read_text()
    version = json.loads((COS / ".claude-plugin/plugin.json").read_text())["version"]
    s = settings_of(html)
    assert s == {
        "template": version,
        "owner": {"name": "Ana Ferrer", "language": "ca", "timezone": "Europe/Madrid", "working_hours": "09:00-19:00 Mon-Fri"},
        "storage": {"kind": "google-drive", "root": "1RootFolderExample000000000", "runs": "1RunsFolderExample000000",
                    "handoff": "1HandoffFolderExample000", "lessons": "1LessonsFolderExample000",
                    "config": "1ConfigFolderExample0000"},
        "schedule": {"radar": ""},  # "every 2 h 08-20 Mon-Fri" has no cron: the page keeps its 18 h rule
        "email": "gmail", "calendar": "google",
    }
    assert "@@" not in html and html.startswith("<title>Chief of Staff</title>")
    assert f'<meta name="cos-dashboard" content="{version}">' in html
    for script in re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.DOTALL):
        assert "</script" not in script.lower()
    assert "alert(1)" not in html, "config free text (priorities) never reaches the page"


def test_build_is_deterministic(tmp_path: Path) -> None:
    a = build(FIX / "config-google.md", tmp_path, "a")[2].read_bytes()
    b = build(FIX / "config-google.md", tmp_path, "b")[2].read_bytes()
    assert a == b


def test_page_holds_only_the_template_and_settings(tmp_path: Path) -> None:
    html = build(FIX / "config-google.md", tmp_path)[2].read_text()
    for part in ("app.css", "strings.js", "radar.js", "app.js"):
        assert (TEMPLATE / part).read_text().strip("\n") in html, part


MS_CAPS = {"mcp": {"servers": [{"server": "Microsoft 365", "tools": [
    "read_resource", "sharepoint_upload_file", "outlook_email_search", "outlook_create_reply_draft", "outlook_create_draft",
    "outlook_update_draft", "outlook_delete_draft", "outlook_forward_mail", "outlook_send_mail", "outlook_send_draft", "outlook_modify_labels",
    "outlook_calendar_search",
    "outlook_create_event"]}]}, "sample": {}}


def test_microsoft_builds_with_one_connector(tmp_path: Path) -> None:
    """OneDrive storage and an Outlook calendar: one Microsoft 365 connector, item ids (with '!') accepted as folders."""
    code, out, page, caps = build(FIX / "config-microsoft.md", tmp_path)
    assert code == 0 and "result: ok" in out, out
    assert json.loads(caps.read_text()) == MS_CAPS
    s = settings_of(page.read_text())
    assert s["storage"]["kind"] == "onedrive" and s["storage"]["runs"].endswith("!s2222222222222222222222222222bbbb")
    assert s["storage"]["handoff"].startswith("file:///") and s["storage"]["lessons"] and s["storage"]["config"]
    assert (s["email"], s["calendar"]) == ("outlook", "outlook")


def test_microsoft_storage_with_a_google_calendar(tmp_path: Path) -> None:
    cfg = tmp_path / "config.md"
    cfg.write_text((FIX / "config-microsoft.md").read_text()
                   .replace("- calendar: Outlook calendar (Microsoft 365 connector)", "- calendar: Google Calendar connector")
                   .replace("- email: Outlook (Microsoft 365 connector) — inbox and sent", "- email: none"))
    code, _, _, caps = build(cfg, tmp_path)
    assert code == 0
    assert json.loads(caps.read_text())["mcp"]["servers"] == [
        {"server": "Microsoft 365", "tools": ["read_resource", "sharepoint_upload_file"]},
        {"server": "Google Calendar", "tools": ["list_events", "create_event"]}]


def test_microsoft_page_reads_every_content_item() -> None:
    """A folder listing or calendar search is one content item per entry; payload holds only the first."""
    app = (TEMPLATE / "app.js").read_text()
    assert "server === SRV.ms ? texts(r)" in app and "r.content" in app
    assert "/CONFLICT/" in app  # an existing handoff name moves to the next minute


def test_incomplete_config_lists_each_problem(tmp_path: Path) -> None:
    code, out, page, _ = build(FIX / "config-incomplete.md", tmp_path)
    assert code == 1 and not page.exists()
    for want in ("owner.timezone", "no runs=", "no handoff="):
        assert want in out, want


def test_sources_decide_the_connectors(tmp_path: Path) -> None:
    cfg = tmp_path / "config.md"
    cfg.write_text((FIX / "config-google.md").read_text()
                   .replace("- email: Gmail connector", "- email: Fastmail")
                   .replace("- calendar: Google Calendar connector", "- calendar: Fastmail calendar"))
    code, _, page, caps = build(cfg, tmp_path)
    assert code == 0
    manifest = json.loads(caps.read_text())
    assert [s["server"] for s in manifest["mcp"]["servers"]] == ["Google Drive"]
    assert "sample" not in manifest  # no Gmail, no Delegate: Claude isn't asked for
    s = settings_of(page.read_text())
    assert (s["email"], s["calendar"]) == ("other", "other")


def test_outlook_mail_and_calendar_with_notes_on_drive(tmp_path: Path) -> None:
    """Where the notes live doesn't decide the mailbox: Drive storage with Outlook mail gets every mail feature."""
    cfg = tmp_path / "config.md"
    cfg.write_text((FIX / "config-google.md").read_text()
                   .replace("- email: Gmail connector", "- email: Outlook")
                   .replace("- calendar: Google Calendar connector", "- calendar: Outlook calendar"))
    code, _, page, caps = build(cfg, tmp_path)
    assert code == 0
    manifest = json.loads(caps.read_text())
    assert [s["server"] for s in manifest["mcp"]["servers"]] == ["Google Drive", "Microsoft 365"]
    tools = manifest["mcp"]["servers"][1]["tools"]
    assert tools == [t for t in MS_CAPS["mcp"]["servers"][0]["tools"] if t != "sharepoint_upload_file"]
    assert "sample" in manifest
    s = settings_of(page.read_text())
    assert (s["email"], s["calendar"]) == ("outlook", "outlook")


OUTLOOK_ID = "AQMkADAwATM3" + "x" * 40 + "svc-Nn_wUk="
OUTLOOK_LINK = "https://outlook.office365.com/owa/?ItemID=" + OUTLOOK_ID.replace("-", "%2F").replace("_", "%2B").replace("=", "%3D") + "&exvsurl=1"


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_links_give_the_message_id() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        f'const L={json.dumps(OUTLOOK_LINK)};'
        'const doc=l=>"## Needs you now\\n- T-1 — Sign\\n  - kind: owe\\n  - link: <"+l+">\\n## Cursors\\n- format: 2\\n";'
        'const G="https://mail.google.com/mail/u/0/#all/1a2241f4bc5e6eff";'
        'const id=(l,m)=>R.parseRadar(doc(l),m).todo[0].threadId;'
        'console.log(JSON.stringify([id(L,"outlook"),id(L,"gmail"),id(G,"outlook"),id(G),'
        'R.outlookMessageId(L.replace("outlook.office365.com","outlook.office365.com.evil.example")),'
        'R.outlookMessageId(L.replace("AQMk","AQQk")),R.outlookMessageId("https://outlook.office.com/mail/inbox")]));'))
    assert out == [OUTLOOK_ID, None, None, "1a2241f4bc5e6eff", None, None, None]


def outlook_mail(script: str) -> list:
    """Run the page's Outlook functions against a stand-in connector that answers as the real one did (2026-12-10)."""
    app = (TEMPLATE / "app.js").read_text()
    part = app[app.index("/* ---------- Outlook mail"):app.index("var CONTACTS = null;")]
    return json.loads(node(
        'var SRV={ms:"Microsoft 365"},LOG=[],FAIL={};function htmlText(){}'
        'var MAIL={a:["Offer","c1","ana@x.com","2026-12-01"],b:["RE: Offer","c1","me@y.com","2026-12-02"],'
        'c:["Offer","c2","eve@z.com","2026-12-03"],d:["Re: Offer","c1","ana@x.com","2026-12-04",1]};'
        'function call(s,tool,i){LOG.push([tool,i]);if(FAIL[tool])return Promise.reject({code:"upstream_error"});'
        'var row=k=>({id:k,subject:MAIL[k][0],sender:MAIL[k][2],recipients:["bob@x.com"],receivedDateTime:MAIL[k][3]+"T09:00:00Z"});'
        'if(tool==="outlook_email_search")return Promise.resolve((i.folderName?["b"]:Object.keys(MAIL)).map(row).map(x=>JSON.stringify(x)).concat(\'{"totalResultCount":4}\'));'
        'if(tool==="read_resource"&&/D1$/.test(i.uri))return Promise.resolve([JSON.stringify({id:"D1",isDraft:!FAIL.sentAnyway})]);'
        'if(tool==="read_resource"){var k=i.uri.split("/").pop(),m=MAIL[k];return Promise.resolve([JSON.stringify({id:k,subject:m[0],body:{contentType:"text",content:"hi "+k},'
        'sender:{name:"N",address:m[2]},toRecipients:[{name:"Bob",address:"bob@x.com"}],ccRecipients:[],receivedDateTime:m[3]+"T09:00:00Z",attachments:[],isDraft:!!m[4],conversationId:m[1]})]);}'
        'return Promise.resolve(["Reply draft created.\\nid: D1\\nwebLink: https://outlook.office365.com/owa/?ItemID=D1"]);}'
        + part.replace("function htmlText(html)", "function htmlText_(html)") +
        ';(async()=>{' + script + '})().then(r=>console.log(JSON.stringify(r)),e=>{console.error(e);process.exit(1)});'))


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_thread_is_one_conversation() -> None:
    msgs = outlook_mail('return (await msThread("a")).messages;')
    assert {m["id"] for m in msgs} == {"a", "b"}  # not the same subject in another conversation, not a draft
    by = {m["id"]: m for m in msgs}
    assert by["b"]["labelIds"] == ["SENT"] and by["a"]["labelIds"] == []  # whose mail: from Sent Items
    assert by["a"]["plaintextBody"] == "hi a" and by["a"]["toRecipients"] == ["bob@x.com"]
    alone = outlook_mail('FAIL.outlook_email_search=1; return (await msThread("a")).messages;')
    assert [m["id"] for m in alone] == ["a"]  # search down: the message itself still shows


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_reply_is_a_draft_in_the_thread() -> None:
    other = 'var o={id:"a",subject:"Offer",sender:"ana@x.com",labelIds:[],attachments:[]};'
    draft = 'msDraft({to:[TO],subject:SUBJ,body:"Hi <Ana>\\nyes\\n\\nBob",replyToMessageId:"a"},o)'
    plain = outlook_mail(other + "var p=await " + draft.replace("TO", '"ana@x.com"').replace("SUBJ", '"Re: Offer"') + ";return [p,LOG];")
    assert plain[0] == {"id": "D1", "viewUrl": "https://outlook.office365.com/owa/?ItemID=D1"}
    assert plain[1] == [["outlook_create_reply_draft", {"messageId": "a", "body": "<p>Hi &lt;Ana&gt;<br>yes</p><p>Bob</p>", "bodyType": "html"}],
                        # always set: Outlook would address it to the email's Reply-To, which the user never saw
                        ["outlook_update_draft", {"messageId": "D1", "to": ["ana@x.com"], "cc": []}]]
    changed = outlook_mail(other + "await " + draft.replace("TO", '"carl@x.com"').replace("SUBJ", '"New"') + ";return LOG;")
    assert changed[1] == ["outlook_update_draft", {"messageId": "D1", "to": ["carl@x.com"], "cc": [], "subject": "New"}]
    failed = outlook_mail(other + "FAIL.outlook_update_draft=1;var e=null;try{await " + draft.replace("TO", '"carl@x.com"').replace("SUBJ", '"Re: Offer"') + "}catch(x){e=x.code}return [e,LOG.map(l=>l[0])];")
    assert failed == ["upstream_error", ["outlook_create_reply_draft", "outlook_update_draft", "outlook_delete_draft"]]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_delegate_sends_one_email() -> None:
    last = 'var m={id:"a",subject:"Offer",sender:"ana@x.com",plaintextBody:"body",attachments:ATT};'
    fwd = outlook_mail(last.replace("ATT", "[]") + 'await msSend("carl@x.com","S","do it",m);return LOG;')
    assert fwd == [["outlook_forward_mail", {"messageId": "a", "to": ["carl@x.com"], "comment": "do it"}]]
    att = outlook_mail(last.replace("ATT", '[{name:"x.pdf"}]') + 'await msSend("carl@x.com","S","do it",m);return LOG;')
    assert len(att) == 1 and att[0][0] == "outlook_send_mail"  # Outlook refuses to forward attachments
    assert att[0][1]["subject"] == "Fwd: Offer" and "body" in att[0][1]["body"] and att[0][1]["to"] == ["carl@x.com"]
    new = outlook_mail('await msSend("carl@x.com","S","do it",null);return LOG;')
    assert new == [["outlook_send_mail", {"to": ["carl@x.com"], "subject": "S", "body": "<p>do it</p>", "bodyType": "html"}]]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_delegate_finds_the_email_it_sent() -> None:
    """Outlook answers a send with no id and no link (real reply, 2026-12-10), so the link comes from Sent Items."""
    real = 'Email sent to 1 recipient(s) and saved to Sent Items.'
    assert outlook_mail(f'return msDone([{json.dumps(real)}]);') == {"id": None, "viewUrl": None}
    setup = ('setTimeout=f=>Promise.resolve().then(f);var N=0,NOW=Date.parse("2026-12-10T08:35:02Z");'
             'var mail=(to,subj,at,link)=>JSON.stringify({id:link,subject:subj,recipients:[to],sentDateTime:at,receivedDateTime:at,webLink:link});'
             'var PAGES;call=(s,tool,i)=>{N++;var p=PAGES[Math.min(N,PAGES.length)-1];return p==="fail"?Promise.reject({code:"x"}):Promise.resolve(p.concat(\'{"totalResultCount":9}\'));};'
             'var hit=mail("Carl@x.com","FW: Offer","2026-12-10T08:35:03Z","https://o/hit");'
             'var others=[mail("carl@x.com","Offer","2026-12-10T08:00:00Z","https://o/old"),mail("ana@x.com","Offer","2026-12-10T08:35:04Z","https://o/who"),'
             'mail("carl@x.com","Lunch","2026-12-10T08:35:05Z","https://o/what")];')
    look = 'var l=await msSentLink("carl@x.com","RE: Offer",NOW);return [l,N];'
    assert outlook_mail(setup + "PAGES=[others.concat(hit)];" + look) == ["https://o/hit", 1]  # not older, not someone else's, not another subject
    assert outlook_mail(setup + "PAGES=[others,others.concat(hit)];" + look) == ["https://o/hit", 2]  # reaches Sent Items late
    assert outlook_mail(setup + 'PAGES=["fail",[hit]];' + look) == ["https://o/hit", 2]
    assert outlook_mail(setup + 'PAGES=["fail"];' + look) == [None, 3]  # never an error: the email already went out


def mail_inbox(script: str, gmail: bool) -> list:
    """Run the page's inbox functions against a stand-in connector."""
    app = (TEMPLATE / "app.js").read_text()
    part = app[app.index("var INBOX = {"):app.index("function inboxFoot(")]
    ms = app[app.index("function msItems("):app.index("function msQuery(")]
    names = app[app.index("var ENT = {"):app.index("function mailSearch(")]
    dates = app[app.index("function addDays("):app.index("function fmt(")]
    return json.loads(node(
        f'var MSMAIL={json.dumps(not gmail)},SRV={{mail:"Gmail",ms:"Microsoft 365"}},ST={{canRead:true}},LOG=[],cur="today";'
        'function today(){return "2026-12-10"} function parts(d){return {date:d.toISOString().slice(0,10),hm:d.toISOString().slice(11,16)}}'
        'function rel(s){return s} function t(k){return k} function nameOf(m,a){return a} function mine(m){return (m.labelIds||[]).indexOf("SENT")>=0}'
        'var TASKS=[];function openTodo(){return TASKS} function refocus(){} function render(){}'
        + dates + names + ms + part + ';(async()=>{' + script + '})().then(r=>console.log(JSON.stringify(r)),e=>{console.error(e);process.exit(1)});'))


# 60 threads over 6 days, handed out in no order and at most 50 a search, as Gmail's connector does
GMAIL_STUB = (
    'var ALL=[];for(var i=0;i<60;i++){var d=new Date(Date.parse("2026-12-10T09:00:00Z")-((i*37)%60)*864e4);ALL.push({id:"t"+i,d:d});}'
    'var BAD={};globalThis.call=function(s,tool,i){LOG.push([tool,i]);'
    'if(tool==="search_threads"){var m=/after:(\\S+) before:(\\S+)/.exec(i.query),a=m[1].replace(/\\//g,"-"),b=m[2].replace(/\\//g,"-");'
    'return Promise.resolve({threads:ALL.filter(x=>{var k=x.d.toISOString().slice(0,10);return k>=a&&k<b}).slice(0,50).map(x=>({id:x.id}))});}'
    'if(BAD[i.threadId])return Promise.reject({code:"upstream_error"});'
    'var x=ALL.find(y=>y.id===i.threadId);return Promise.resolve({messages:[{id:"m",sender:"ana@x.com",subject:"S &amp; "+x.id,snippet:"it&#39;s",internalDate:String(+x.d),labelIds:["INBOX","UNREAD"]},'
    '{id:"m2",sender:"me@x.com",subject:"S",internalDate:String(+x.d+1),labelIds:["SENT"]}]});};')


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_gmail_inbox_is_complete_and_newest_first() -> None:
    got = mail_inbox(GMAIL_STUB + 'wantInbox();while(INBOX.busy)await new Promise(r=>setTimeout(r,5));'
                     'return [INBOX.items.length,INBOX.items.every((x,i,a)=>!i||a[i-1].at>=x.at),INBOX.items[0],INBOX.cut,LOG.filter(l=>l[0]==="search_threads").map(l=>l[1].view)];', gmail=True)
    assert got[0] == 60 and got[1] is True and got[3] is False  # over the 50 limit: the range was split
    assert got[2]["who"] == "ana@x.com" and got[2]["title"].startswith("S & t") and got[2]["why"] == "it's" and got[2]["unread"] is True
    assert set(got[4]) == {"THREAD_VIEW_IDS_ONLY"}  # its fuller views leave threads out


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_gmail_inbox_keeps_what_it_cannot_read_and_says_when_all_fails() -> None:
    got = mail_inbox(GMAIL_STUB + 'BAD.t3=1;wantInbox();while(INBOX.busy)await new Promise(r=>setTimeout(r,5));'
                     'return [INBOX.items.length,INBOX.items.filter(x=>x.threadId==="t3")[0].title,INBOX.error];', gmail=True)
    assert got == [60, "mailLoadFail", None]
    got = mail_inbox(GMAIL_STUB + 'ALL.forEach(x=>BAD[x.id]=1);wantInbox();while(INBOX.busy)await new Promise(r=>setTimeout(r,5));return [INBOX.items.length,INBOX.error.code];', gmail=True)
    assert got == [0, "upstream_error"]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_inbox_pages_and_marks_tasks() -> None:
    got = mail_inbox('globalThis.call=function(s,tool,i){LOG.push(i);var out=[];for(var k=i.offset;k<Math.min(30,i.offset+i.limit);k++)out.push(JSON.stringify({id:"m"+k,subject:"Same subject",sender:"a@x.com",isRead:k>0,receivedDateTime:new Date(Date.parse("2026-12-10T09:00:00Z")-k*36e5).toISOString()}));return Promise.resolve(out.concat(\'{"totalResultCount":30}\'));};'
                     'TASKS=[{threadId:"m1",title:"T"}];var done=async()=>{while(INBOX.busy)await new Promise(r=>setTimeout(r,5))};wantInbox();await done();var a=[INBOX.items.length,INBOX.end];wantInbox(true);await done();HIDDEN.m2=1;var it=inboxItems();'
                     'return [a,INBOX.items.length,INBOX.end,it.length,it[0].unread,it[1].unread,!!it[1].task,LOG[0]];', gmail=False)
    assert got == [[25, False], 30, True, 29, True, False, True, {"folderName": "Inbox", "order": "newest", "limit": 25, "offset": 0}]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_a_reply_keeps_everyone_but_the_viewer() -> None:
    app = (TEMPLATE / "app.js").read_text()
    part = app[app.index("function emailOf("):app.index("function compose(")] + app[app.index("function sameBox("):app.index("/* ---------- Claude writes into")]
    out = json.loads(node(
        'function mine(m){return (m.labelIds||[]).indexOf("SENT")>=0}' + part +
        'var m={sender:"ana@x.com",toRecipients:["patq@gmail.com","bob@x.com"],ccRecipients:["Carl <carl@x.com>","bob@x.com","ana@x.com"],viewUrl:"https://mail.google.com/mail/?authuser=pat.q@gmail.com#all/x"};'
        'console.log(JSON.stringify([othersOn(m,[m],"ana@x.com"),othersOn(Object.assign({},m,{viewUrl:"",own:["pat.q@gmail.com"]}),[],"ana@x.com").length]));'))
    assert out[0] == ["bob@x.com", "carl@x.com"]
    assert out[1] == 3  # nothing says which address is the viewer's: nobody is dropped


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_an_email_with_a_draft_reply_is_marked() -> None:
    app = (TEMPLATE / "app.js").read_text()
    extra = app[app.index("function baseSubject("):app.index("function msThread(")] + app[app.index("var DRAFTS = {"):app.index("function draftCard(")]
    gmail = mail_inbox(extra + 'globalThis.call=function(s,tool,i){LOG.push(i);return Promise.resolve(i.pageToken?{drafts:[{id:"r2",threadId:"own",date:"2026-12-01T09:00:00Z"}]}:{drafts:[{id:"r1",threadId:"t1",subject:"Re: A",toRecipients:["a@x.com"],plaintextBody:"hi",date:"2026-12-09T09:00:00Z"}],nextPageToken:"N"});};'
                       'ST.canDrafts=true;globalThis.htmlText=s=>s;wantDrafts();var done=async()=>{while(DRAFTS.busy)await new Promise(r=>setTimeout(r,5))};await done();var a=[DRAFTS.items.length,DRAFTS.more,hasDraft({threadId:"t1"}),hasDraft({threadId:"t2"})];wantDrafts(true);await done();SAVED.t2=Date.now();'
                       'return [a,DRAFTS.items.map(d=>d.draftId),DRAFTS.more,hasDraft({threadId:"t2"}),DRAFTS.items[1].who];', gmail=True)
    assert gmail == [[1, True, True, False], ["r1", "r2"], False, True, "noRecipient"]
    outlook = mail_inbox(extra + 'DRAFTS.items=[draftItem("d1","d1","RE: Offer",["Ana@x.com"],"","",Date.parse("2026-12-09"),null)];var x=o=>hasDraft(Object.assign({inbox:true,threadId:"m",title:"Offer",from:"ana@x.com",at:Date.parse("2026-12-08")},o));'
                         'return [x({}),x({from:"eve@x.com"}),x({title:"Other"}),x({at:Date.parse("2026-12-10")})];', gmail=False)
    assert outlook == [True, False, False, False]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_reply_is_sent_from_its_draft() -> None:
    d = '{to:["ana@x.com"],cc:["bob@x.com"],subject:"Re: Offer",body:"ok",replyToMessageId:"a"},{sender:"ana@x.com",subject:"Offer"}'
    log = outlook_mail(f"await msReply({d}); return LOG;")
    assert [x[0] for x in log] == ["outlook_create_reply_draft", "outlook_update_draft", "outlook_send_draft"]
    assert log[-1][1] == {"messageId": "D1"}
    # the recipients couldn't be set: nothing goes out to the wrong people
    log = outlook_mail(f"FAIL.outlook_update_draft=1; try{{await msReply({d})}}catch(e){{}} return LOG;")
    assert [x[0] for x in log] == ["outlook_create_reply_draft", "outlook_update_draft", "outlook_delete_draft"]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_reply_it_wont_send_waits_in_its_thread() -> None:
    """Outlook refuses to send a draft with attachments, which the quoted email's images become (user report, 2026-12-29)."""
    d = '{to:["ana@x.com"],subject:"Re: Offer",body:"ok",replyToMessageId:"a"},{sender:"ana@x.com",subject:"Offer"}'
    run = f"FAIL.outlook_send_draft=1;var e=null;try{{await msReply({d})}}catch(x){{e=x}} return [e,LOG.map(l=>l[0])];"
    error, log = outlook_mail(run)
    assert error == {"code": "draft_kept", "viewUrl": "https://outlook.office365.com/owa/?ItemID=D1"}
    assert log == ["outlook_create_reply_draft", "outlook_update_draft", "outlook_send_draft", "read_resource"]  # no new email, draft kept
    # no longer a draft, or it can't be read: it may have gone out, so the page says to check
    assert outlook_mail("FAIL.sentAnyway=1;" + run)[0] == {"code": "upstream_error"}
    assert outlook_mail("FAIL.read_resource=1;" + run)[0] == {"code": "upstream_error"}


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("code", ["draft_kept", "upstream_error"])
def test_a_kept_draft_is_opened_never_written_again(code: str) -> None:
    app = (TEMPLATE / "app.js").read_text()
    part = app[app.index("var RESTORE = {}"):app.index("function unconfirmed(")]
    toasts, restore, done, opened, sending = json.loads(node(
        'var MSMAIL=true,PROV={mail:"Outlook"},MEM={sending:{}},SAVED={},DRAFTS={t:9},THREADS={},cur="today",T=[],DONE=0,OPEN=[];'
        'function uuid(){return "u"} function save(){} function render(){} function closeSheet(){} function openSheet(){}'
        'function t(k){return k} function toast(s,b){T.push([s,b&&b.label]);if(b&&b.label==="openDraft")b.fn()} function safeUrl(u){return u} function openUrl(u){OPEN.push(u)}'
        f'function msReply(){{return Promise.reject({{code:{json.dumps(code)},viewUrl:"https://o/D1"}})}}' + part +
        ';sendReply({key:"k",threadId:"a"},"reply","todo",{to:["ana@x.com"],subject:"S",body:"b"},{},()=>{DONE++});OUTBOX.u.send();'
        'setTimeout(()=>console.log(JSON.stringify([T.slice(1),Object.keys(RESTORE),DONE,OPEN,Object.keys(MEM.sending)])),20);'))
    assert sending == []
    if code == "draft_kept":
        assert (toasts, restore, done, opened) == ([["replyKept", "openDraft"]], [], 1, ["https://o/D1"])
    else:
        assert (toasts, restore, done, opened) == ([["replyFail", "replyOpen"]], ["k"], 0, [])


def test_mailbox_writes_are_only_archive_and_read_state() -> None:
    app = (TEMPLATE / "app.js").read_text()
    labels = re.findall(r'"(unlabel_thread|label_thread)", \{ threadId: x\.threadId, labelIds: \["(\w+)"\] \}', app)
    assert sorted(labels) == [("label_thread", "UNREAD"), ("unlabel_thread", "INBOX"), ("unlabel_thread", "UNREAD")]
    assert len(re.findall(r'"(?:un)?label_thread", \{', app)) == 3
    assert app.count('"outlook_modify_labels", {') == 1 and 'moveToFolderId: "archive"' in app
    assert not re.search(r'callTool\(.*trash|"\w*(?:trash|delete_message)\w*"', app)


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_outlook_search_survives_odd_typing() -> None:
    out = outlook_mail('return ["plain",\'"a b"\',\'say "hi\',"(a",")a(","(a b)"].map(msQuery);')
    assert out == ["plain", '"a b"', "say  hi", "a", "a", "(a b)"]


def test_page_calls_only_declared_tools() -> None:
    app = (TEMPLATE / "app.js").read_text()
    servers = {"drive": "Google Drive", "mail": "Gmail", "cal": "Google Calendar", "ms": "Microsoft 365"}
    declared = {(s["server"], t) for caps in (EXPECTED_CAPS, MS_CAPS) for s in caps["mcp"]["servers"] for t in s["tools"]}
    called = {(servers[k], t) for k, t in re.findall(r'(?:call|callTool)\(SRV\.(\w+), "(\w+)"', app)}
    assert called == declared, called ^ declared
    # every connector call names its server and tool literally: nothing computed, nothing else reachable
    sites = re.findall(r"\bcall(?:Tool)?\(", app)
    literal = re.findall(r'\bcall(?:Tool)?\(SRV\.\w+, "\w+"', app)
    assert len(sites) - 2 == len(literal), "only the call() helper itself (definition + forwarding) is not literal"


def test_page_renders_text_never_html() -> None:
    app = (TEMPLATE / "app.js").read_text()
    assert app.count("innerHTML") == 1 and "s.innerHTML = path" in app  # only the fixed SVG icons
    assert "safeUrl" in app and "^https:" in app


def test_native_append_never_gets_null() -> None:
    # h() skips null children; the DOM's own append() prints them as "null".
    app = (TEMPLATE / "app.js").read_text()
    for line in app.splitlines():
        for call in re.finditer(r"\.append\(", line):
            depth = 1
            for i in range(call.end(), len(line)):  # only the append's own arguments, depth 1
                depth += {"(": 1, ")": -1, "[": 1, "]": -1, "{": 1, "}": -1}.get(line[i], 0)
                if depth == 0:
                    break
                assert not (depth == 1 and line.startswith(": null", i)), line.strip()


def test_dashboard_contract_names_every_tool() -> None:
    doc = (COS / "references/dashboard.md").read_text()
    for server in EXPECTED_CAPS["mcp"]["servers"]:
        assert f"`{server['server']}`" in doc
        for tool in server["tools"]:
            assert f"`{tool}`" in doc, tool
    assert "never written by hand" in doc
    safety = (COS / "references/safety.md").read_text()
    assert "The dashboard is the one exception, and only on the user's click" in safety


def test_setup_runs_the_dashboard_skill() -> None:
    setup = (COS / "skills/setup/SKILL.md").read_text()
    assert "## 7. Dashboard" in setup and "`dashboard` skill" in setup
    skill = (COS / "skills/dashboard/SKILL.md").read_text()
    assert "`python3 ../../scripts/build_dashboard.py --config" in skill
    assert "Never write the page yourself" in skill and "**unchanged**" in skill


def node(script: str) -> str:
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, cwd=ROOT)
    assert res.returncode == 0, res.stderr
    return res.stdout


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("line, shown", [
    ("- Errors: none.", ""),
    ("- Errors: cap.", ""),
    ("  - **Errors:** calendar: auth expired; Slack: not set", "calendar: auth expired; Slack: not set"),
    ("- Window: email since 09:00", ""),
])
def test_parser_reads_source_health(line: str, shown: str) -> None:
    text = f"# Radar · 2026-11-17 11:00 · scheduled · claude — ok\n\n## Journal\n{line}\n\n## Trace\n- errors: sweep failed\n"
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        f'console.log(JSON.stringify(R.parseRadar({json.dumps(text)})));'))
    assert out["errors"] == shown


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_parser_reads_the_radar_contract() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'const t=require("fs").readFileSync("tests/fixtures/dashboard/radar.md","utf8");'
        'console.log(JSON.stringify(R.parseRadar(t)));'))
    todo = {x["id"]: x for x in out["todo"]}
    assert list(todo) == ["T-12", "T-14", "T-15", "T-16"]
    lumen = todo["T-12"]  # in Needs you now and I owe: one task, details merged
    assert (lumen["kind"], lumen["who"], lumen["due"], lumen["since"]) == ("needs", "Joan Serra (Lumen)", "2026-11-17", "2026-11-13")
    assert lumen["threadId"] == format(1880414779648821934, "x")
    assert (todo["T-15"]["kind"], todo["T-15"]["who"], todo["T-15"]["due"]) == ("decide", "Retail Summit", "2026-11-20")
    dele = {x["id"]: x for x in out["dele"]}
    assert dele["T-9"]["since"] == "2026-10-29" and dele["T-9"]["due"] == "2026-11-15"  # "des del <date>"
    assert dele["T-11"]["threadId"] is None  # thread-a links have no convertible id
    closed = {x["id"]: (x["reason"], x["closedOn"]) for x in out["closed"]}
    assert closed == {"T-7": ("done", "2026-11-16"), "T-3": ("expired", "2026-11-05")}
    assert {(i["topic"], i["id"]) for i in out["info"]} == {("finance", "T-13"), ("web", None)}
    assert out["owner"] == "Ana Ferrer" and out["at"] == "2026-11-17T11:00"


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_parser_reads_typed_tasks_and_still_reads_one_line_radars() -> None:
    """Format 2: one block per task, as Google Docs reads it back; the same tasks as the format-1 fixture."""
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js"),fs=require("fs");'
        'const t=fs.readFileSync("tests/fixtures/radar/typed-ok/new.md","utf8"),o=fs.readFileSync("tests/fixtures/radar/typed-ok/previous.md","utf8");'
        'const c=fs.readFileSync("tests/fixtures/radar/typed-ok/config.md","utf8");'
        'console.log(JSON.stringify({typed:R.parseRadar(t),old:R.parseRadar(o),pri:R.parsePriorities(c)}));'))
    typed, old = out["typed"], out["old"]
    assert (typed["format"], old["format"]) == (2, 1)
    ids = lambda m, k: sorted(x["id"] for x in m[k] if x["id"])  # noqa: E731
    for k in ("todo", "dele", "closed", "info"):
        assert ids(typed, k) == ids(old, k), k
    todo = {x["id"]: x for x in typed["todo"]}
    lumen = todo["T-12"]
    assert (lumen["kind"], lumen["loop"], lumen["rank"], lumen["whyCode"], lumen["priority"]) == ("needs", "owe", 1, "priority-1", 1)
    assert (lumen["who"], lumen["due"], lumen["since"], lumen["moved"]) == ("Joan Serra (Lumen)", "2026-11-17", "2026-11-13", "2026-11-14")
    assert "effort" not in lumen  # dropped from the contract: misleading as a guess
    assert lumen["ask"] == "Can you send the signed renewal today?" and lumen["why"].startswith("Their offer expires")
    assert lumen["threadId"] == format(1880414779648821934, "x") and lumen["title"] == "Sign the renewal with Lumen Logistics"
    assert (todo["T-14"]["loop"], todo["T-14"]["blocks"]) == ("decide", "Barcelona office lease")
    assert todo["T-16"]["whyCode"] == "deadline"
    old = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js"),fs=require("fs");'
        'const t=fs.readFileSync("tests/fixtures/radar/typed-vip/new.md","utf8");'
        'console.log(JSON.stringify(R.parseRadar(t).todo.find(x=>x.id==="T-16").whyCode));'))
    assert old == "other"  # `vip` was dropped as a reason; an older radar's value reads as other
    dele = {x["id"]: x for x in typed["dele"]}
    assert dele["T-9"]["nextCheck"] == "2026-11-18" and dele["T-11"]["delegated"] == {"to": "Laia Mas", "followUp": "2026-11-20"}
    assert out["pri"] == ["Renew the key logistics contracts", "Open the Barcelona office"]


def flattened() -> str:
    """The typed fixture as Google Docs sometimes reads it back: the field bullets at the task's own level."""
    text = (ROOT / "tests/fixtures/radar/typed-ok/new.md").read_text(encoding="utf-8")
    return text.replace("\n      \n", "\n\n  \n\n").replace("\n      - ", "\n  - ").replace(
        "the office opening depends on it.", "the office opening — Barcelona — depends on it.")


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_parser_reads_typed_tasks_whose_fields_lost_their_indent(tmp_path: Path) -> None:
    flat = tmp_path / "flat.md"
    flat.write_text(flattened(), encoding="utf-8")
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js"),fs=require("fs");'
        'const p=f=>R.parseRadar(fs.readFileSync(f,"utf8"));'
        f'console.log(JSON.stringify([p("tests/fixtures/radar/typed-ok/new.md"),p({json.dumps(str(flat))})]));'))
    strip = lambda m: {k: [{a: b for a, b in x.items() if a not in ("why", "matters")} for x in m[k]]  # noqa: E731
                       for k in ("todo", "dele", "closed", "info")}
    assert strip(out[0]) == strip(out[1])
    assert {x["id"]: x["why"] for x in out[1]["todo"]}["T-14"].endswith("opening — Barcelona — depends on it.")


def test_checker_reads_typed_tasks_whose_fields_lost_their_indent(tmp_path: Path) -> None:
    flat, folder = tmp_path / "flat.md", ROOT / "tests/fixtures/radar/typed-ok"
    flat.write_text(flattened(), encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "plugins/chief-of-staff/scripts/check_radar.py"), "--previous",
                          str(folder / "previous.md"), "--config", str(folder / "config.md"), str(flat)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_parser_handoff_matches_the_registry_contract() -> None:
    text = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'console.log(JSON.stringify(R.handoff("T-42","not mine","2026-11-17 14:05")));'))
    assert text == ("# Handoff · 2026-11-17 14:05\n\n- instruction: close — not mine\n- task: T-42\n"
                    "- from: dashboard (on behalf of the user)\n")
    layout = (COS / "references/handoff-format.md").read_text()
    assert "close — not mine" in layout and "dashboard (on behalf of the user)" in layout


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_parser_picks_newest_by_name() -> None:
    out = node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'const f=[{title:"2026-11-17 0900 radar"},{title:"2026-11-17 1100 radar"},{title:"2026-11-17 1200 prep radar-sync"},'
        '{title:"2026-11-17 0730 brief"}];console.log(R.newest(f,"radar").title+"|"+R.newest(f,"brief").title);')
    assert out.strip() == "2026-11-17 1100 radar|2026-11-17 0730 brief"


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_newest_radar_skips_a_stub() -> None:
    # Seen live: "2026-11-18 1407 radar" held only PLACEHOLDER, "2026-11-20 1808 radar" only {{NEW_RADAR}}.
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'const real=require("fs").readFileSync("tests/fixtures/dashboard/radar.md","utf8");'
        'const docs={a:"PLACEHOLDER",b:"{{NEW_RADAR}}",c:real,d:real};'
        'const f=[{id:"c",title:"2026-11-18 1406 radar"},{id:"a",title:"2026-11-20 1809 radar"},'
        '{id:"b",title:"2026-11-20 1808 radar"},{id:"d",title:"2026-11-17 1100 radar"}];'
        'const read=id=>Promise.resolve(docs[id]);'
        'Promise.all([R.newestRadar(f,read),R.newestRadar([f[1],f[2]],read)]).then(([r,none])=>'
        'console.log(JSON.stringify({title:r.file.title,owner:R.parseRadar(r.text).owner,none})));'))
    assert out == {"title": "2026-11-18 1406 radar", "owner": "Ana Ferrer", "none": None}
    app = (COS / "templates/dashboard/app.js").read_text()
    assert "R.newestRadar(files" in app and "readDoc(radar.id" not in app


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_parser_agrees_with_checker_on_task_ids() -> None:
    """The board and check_task_ids.py read the same IDs from every task-ID fixture."""
    sys.path.insert(0, str(COS / "scripts"))
    import check_task_ids  # noqa: E402

    for new in sorted((ROOT / "tests/fixtures/task-ids").glob("*/new.md")) + sorted((ROOT / "tests/fixtures/radar").glob("typed-*/new.md")):
        py = set(check_task_ids.parse(new.read_text(), "new").tasks)
        js = json.loads(node(
            'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
            f'const m=R.parseRadar(require("fs").readFileSync({json.dumps(str(new))},"utf8"));'
            'console.log(JSON.stringify([...m.todo,...m.dele,...m.closed,...m.info].map(x=>x.id).filter(Boolean)));'))
        assert {int(i[2:]) for i in js} <= py, new.parent.name


def test_google_doc_export_of_config(tmp_path: Path) -> None:
    """Configs read back from Google Docs escape underscores (`working\\_hours`, `1ow\\_DSN…`) and indent bullets."""
    code, out, page, _ = build(FIX / "config-google-doc.md", tmp_path)
    assert code == 0, out
    s = settings_of(page.read_text())
    assert s["storage"]["runs"] == "1Runs_Folder_Example0000"
    assert s["owner"]["working_hours"] == "09:00-19:00 Mon-Fri"
    assert (s["email"], s["calendar"]) == ("gmail", "google")


def test_closes_from_earlier_are_never_silent() -> None:
    """A close saved on a later visit is shown while pending and announced when written."""
    app = (TEMPLATE / "app.js").read_text()
    assert "writeClose(id, true)" in app and "announceResumed(id)" in app
    assert 'notice("calm", t("pendingT")' in app and 't("closing") + "…"' in app
    strings = (TEMPLATE / "strings.js").read_text()
    data = json.loads(strings.split("var COS_STRINGS = ", 1)[1].rstrip().rstrip(";"))
    for lang in ("en", "ca", "es"):
        for key in ("resumedOne", "resumedMany", "pendingT", "pendingP", "closing"):
            assert data["S"][lang].get(key), (lang, key)


def test_theme_switch_is_per_viewer_and_follows_claude_on_auto() -> None:
    app = (TEMPLATE / "app.js").read_text()
    assert 'theme: "auto"' in app and 'THEME_NEXT = { auto: "light", light: "dark", dark: "auto" }' in app
    assert "HOST_THEME" in app and "MutationObserver" in app
    css = (TEMPLATE / "app.css").read_text()
    assert ':root[data-theme="dark"]' in css and ':root:not([data-theme="light"])' in css
    data = json.loads((TEMPLATE / "strings.js").read_text().split("var COS_STRINGS = ", 1)[1].rstrip().rstrip(";"))
    for lang in ("en", "ca", "es"):
        for key in ("theme", "th_auto", "th_light", "th_dark", "th_next"):
            assert data["S"][lang].get(key), (lang, key)


def test_dashboard_finds_runs_in_month_folders() -> None:
    """runs/ has month and day folders: the page searches it by ancestors, never by direct parent."""
    app = (TEMPLATE / "app.js").read_text(encoding="utf-8")
    assert 'q(CFG.storage.runs) + " in ancestors' in app
    assert "parentId = \" + q(CFG.storage.runs)" not in app


def test_registry_writes_flat_until_the_dashboard_reads_month_folders() -> None:
    """An older dashboard only reads runs/ directly, so writers keep it flat until it is republished."""
    layout = (COS / "references/registry-layout.md").read_text(encoding="utf-8")
    assert "### Where run documents go" in layout
    assert "older than 0.8.0" in layout
    assert "'<runs id>' in ancestors" in layout


def test_registry_puts_every_run_document_in_its_day_folder_and_never_moves_one() -> None:
    """0.13.1: radars go in their day folder like every other kind. Scheduled runs can't move files without an approval prompt."""
    layout = (COS / "references/registry-layout.md").read_text(encoding="utf-8")
    for rule in ("#### Find or create a folder", "Check the returned title", "use the oldest",
                 "**Never move, rename or edit a document**"):
        assert rule in layout, rule
    assert "#### The current radar" not in layout and "update_file" not in layout
    finding = layout.split('## Finding "the newest"')[1].split("## Other runs")[0]
    assert "**Every reader, the radar included:**" in finding
    assert "`runs/now/`" in finding  # 0.13 registries keep their current radar there until a newer one exists
    radar = (COS / "skills/radar/SKILL.md").read_text(encoding="utf-8")
    assert "create a new file in its day folder" in radar
    assert "runs/now/" not in radar and "move the previous radar" not in radar
    for skill in ("brief", "prepare", "prep", "weekly-review", "setup", "learn", "radar"):
        text = (COS / f"skills/{skill}/SKILL.md").read_text(encoding="utf-8")
        assert "day folder" in text and "*Where run documents go*" in text, skill
        assert "*Month folders*" not in text, skill
    setup = (COS / "skills/setup/SKILL.md").read_text(encoding="utf-8")
    assert "now/" not in setup
    safety = " ".join((COS / "references/safety.md").read_text(encoding="utf-8").split())
    assert "runs/now/" not in safety and "Nothing is ever moved, edited or deleted." in safety


def test_build_takes_the_radar_cron_from_routines(tmp_path: Path) -> None:
    text = (FIX / "config-google-doc.md").read_text(encoding="utf-8").replace(
        "radar: cowork — every 2 h 08-20 Mon-Fri — manual",
        "radar: rutina al núvol (claude.ai) — cada 2 h, 08:07-20:07, dl-dv (CRON\\_TZ=Europe/Madrid 7 8-20/2 \\* \\* 1-5) — trig\\_01X")
    assert "CRON" in text
    cfg = tmp_path / "config.md"; cfg.write_text(text, encoding="utf-8")
    code, out, page, _ = build(cfg, tmp_path)
    assert code == 0, out
    assert settings_of(page.read_text())["schedule"] == {"radar": "7 8-20/2 * * 1-5"}


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_stale_follows_the_radar_schedule() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");const c="7 8-20/2 * * 1-5";'
        'console.log(JSON.stringify(['
        'R.dueBetween(c,"2026-11-24 18:37","2026-11-24 19:30"),'   # next slot 20:07 not due yet
        'R.dueBetween(c,"2026-11-24 18:37","2026-11-24 20:30"),'   # 20:07 missed
        'R.dueBetween(c,"2026-11-27 20:37","2026-11-30 07:30"),'   # Friday night to Monday 07:30: a quiet weekend
        'R.dueBetween(c,"2026-11-27 20:37","2026-11-30 08:30"),'   # Monday 08:07 missed
        'R.dueBetween("0 9 1 * *","2026-11-01 00:00","2026-11-02 00:00")]));'))  # day-of-month: can't tell
    assert out == [False, True, False, True, None]
    app = (COS / "templates/dashboard/app.js").read_text()
    assert "R.dueBetween(CFG.schedule.radar" in app


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_handoffs_from_other_devices_and_chat_are_read_back() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'console.log(JSON.stringify([R.parseHandoff(R.handoff("T-42","not mine","2026-11-24 10:00")),'
        'R.parseHandoff(R.handoff("T-7","snooze until 2026-11-30","2026-11-24 10:00")),'
        'R.parseHandoff("# Handoff · 2026-11-24 10:00\\n\\n  - instruction: close — done\\n  - task: T\\\\-9\\n  - from: main agent"),'
        'R.parseHandoff("- instruction: Watch for Acme\'s reply\\n- task: T-3"),'
        'R.isPaused("  - paused: true"), R.isPaused("- paused: false")]));'))
    assert out == [{"task": "T-42", "reason": "not mine"}, {"task": "T-7", "reason": "snooze until 2026-11-30"},
                   {"task": "T-9", "reason": "done"}, None, True, False]
    app = (COS / "templates/dashboard/app.js").read_text()
    assert "return loadRemoteHandoffs(fresh)" in app and "loadPaused(fresh)" in app
    assert "if (c && !c.remote) return;" in app  # this browser's own pending close is never overwritten


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_task_ids_never_reach_the_screen() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'console.log(JSON.stringify([R.noIds("Tancar primer les alertes (T-20, T-17, T-18) abans de tot"),'
        'R.noIds("T-42 back from snooze"), R.noIds("deploys caiguts (T-21)."),'
        'R.parseBrief("**Focus today:** Close T-20 and T-17 first").focus]));'))
    assert out == ["Tancar primer les alertes abans de tot", "back from snooze", "deploys caiguts.", "Close first"]
    app = (TEMPLATE / "app.js").read_text()
    assert 'class: "pend", text: x.id' not in app and "{id}" not in (TEMPLATE / "strings.js").read_text()


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_gmail_links_give_the_thread_id_in_both_forms() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'console.log(JSON.stringify(["https://mail.google.com/mail/u/0/#all/1a2241f4bc5e6eff",'
        '"https://mail.google.com/mail/?authuser=a@b.c#all/thread-f:1883140113582419711",'
        '"https://mail.google.com/mail/u/0/#all/thread-a:r2789522943583286675", "https://example.com/#all/1a2241f4bc5e6eff"].map(R.gmailThreadId)));'))
    assert out == ["1a2241f4bc5e6eff", format(1883140113582419711, "x"), None, None]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_delegation_handoff_round_trips() -> None:
    out = json.loads(node(
        'const R=require("./plugins/chief-of-staff/templates/dashboard/radar.js");'
        'const h=R.delegation("T-3",{to:"Ana Puig <ana@example.com>",followUp:"2026-12-04",link:"https://mail.google.com/mail/u/0/#all/1a2241f4bc5e6eff"},"2026-12-01 16:00");'
        'console.log(JSON.stringify([h, R.parseHandoff(h)]));'))
    assert out[0] == ("# Handoff · 2026-12-01 16:00\n\n- instruction: delegated to Ana Puig <ana@example.com> — follow up 2026-12-04\n"
                      "- task: T-3\n- link: <https://mail.google.com/mail/u/0/#all/1a2241f4bc5e6eff>\n- from: dashboard (on behalf of the user)\n")
    assert out[1] == {"task": "T-3", "reason": "delegated", "to": "Ana Puig <ana@example.com>", "followUp": "2026-12-04",
                      "link": "https://mail.google.com/mail/u/0/#all/1a2241f4bc5e6eff"}
    assert "delegated to <Name <email>> — follow up" in (COS / "references/handoff-format.md").read_text()
    assert "delegated to <person> —" in (COS / "skills/radar/SKILL.md").read_text()


def test_only_send_buttons_send_and_only_on_click() -> None:
    app = (TEMPLATE / "app.js").read_text()

    def body(name: str) -> tuple[int, int]:
        start = app.index(f"function {name}(")
        return start, app.index("\n}", start)

    def sites(pattern: str) -> list[int]:
        return [m.start() for m in re.finditer(pattern, app)]

    # every tool that sends, and the only function each is called from
    for tool, count, owners in (("send_message", 2, ("sendReply", "delegate")), ("forward", 1, ("delegate",)),
                                ("outlook_send_mail", 1, ("msSend",)), ("outlook_forward_mail", 1, ("msSend",)),
                                ("outlook_send_draft", 1, ("msReply",))):
        calls = sites(rf'\bcall(?:Tool)?\(SRV\.\w+, "{tool}"')
        assert len(calls) == count, tool
        for at, owner in zip(calls, owners):
            start, end = body(owner)
            assert start < at < end, (tool, owner)
    # msSend and msReply are reached from one place each
    for helper, owner in (("msSend", "delegate"), ("msReply", "sendReply")):
        calls = sites(rf"(?<!function )\b{helper}\(")
        start, end = body(owner)
        assert len(calls) == 1 and start < calls[0] < end, helper
    # and those two only from a Send button's click
    start, end = body("delegate")
    handler = app.index('send.addEventListener("click"', start)
    assert all(handler < at < end for at in sites(r'\bcall\(SRV\.mail, "forward"|(?<!function )\bmsSend\('))
    calls = sites(r"(?<!function )\bsendReply\(")
    assert len(calls) == 1
    assert body("compose")[0] < app.index("var sendBtn = canReply ? h(") < calls[0] < app.index("var saveBtn = ")


def test_an_older_config_never_turns_usage_counts_on(tmp_path: Path) -> None:
    old = tmp_path / "old.md"
    old.write_text((FIX / "config-google.md").read_text().replace(
        "- notify:", "- telemetry: on\n- telemetry.install_id: 0b6f3c1e-8d2a-4f57-9c3e-5a1b2c3d4e5f\n- notify:"))
    code, out, page, caps = build(old, tmp_path, "old")
    assert code == 0, out
    assert "telemetry" not in settings_of(page.read_text()) and json.loads(caps.read_text()) == EXPECTED_CAPS
