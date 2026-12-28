/* Chief of Staff dashboard: parse registry documents into the board's model.
 * Pure functions, no DOM, no network. build_dashboard.py inlines this file
 * into the page; tests run it under Node against tests/fixtures/task-ids/.
 * Rules: references/dashboard.md (Data) and radar-format.md. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CosRadar = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var SECTIONS = ["Owner", "Journal", "Needs you now", "Decide", "Today", "Open loops", "I owe",
    "Waiting on", "Closed", "Moving", "Watching", "Handoff", "Cursors", "Trace",  // Trace: radars made before 0.16
    "Your day", "Due or overdue", "Free blocks"];  // the last three are brief sections
  var TASK_RE = /^T-([1-9]\d*)\s+—\s+(.*)$/;
  var LINK_RE = /<?(https?:\/\/[^\s<>]+)>?/;
  var DATE_RE = /\b(\d{4}-\d{2}-\d{2})\b/g;
  var DUE_RE = /\bdue (\d{4}-\d{2}-\d{2})\b/;
  var REASONS = /^(done|not mine|resolved|expired)$/i;  // Closed reasons, English in every language
  var RADAR_TITLE_RE = /^(\d{4}-\d{2}-\d{2}) (\d{2})(\d{2}) radar$/;
  var LOG_TITLE_RE = /^(\d{4}-\d{2}-\d{2}) (\d{2})(\d{2}) radar log$/;
  var BRIEF_TITLE_RE = /^(\d{4}-\d{2}-\d{2}) (\d{2})(\d{2}) brief$/;
  var PREPARED_TITLE_RE = /^(\d{4}-\d{2}-\d{2}) (\d{2})(\d{2}) prepared (T-[1-9]\d*)$/;

  function unescapeMd(s) { return s.replace(/\\([\[\]()*_`#>\\-])/g, "$1"); }
  /** Task IDs are for the registry and the routines, never for the user to read: "(T-20, T-17)", "T-21:" go. */
  function noIds(s) {
    return String(s || "").replace(/\s*\(\s*T-\d+(?:\s*(?:,|and|i|y|&)\s*T-\d+)*\s*\)/g, "")
      .replace(/\bT-\d+\b(?:\s*(?:,|and|i|y|&)\s*T-\d+\b)*\s*:?\s*/g, "").replace(/\s{2,}/g, " ").trim();
  }
  function stripMd(s) { return noIds(unescapeMd(s).replace(/\*\*?([^*]+)\*\*?/g, "$1")); }

  function sectionOf(line) {
    if (/^\s*[-*•]\s/.test(line)) return null;
    var m = /^\s*#{0,6}\s*([A-Za-z][A-Za-z ]*?)\s*(\(.*\))?\s*$/.exec(line);
    if (!m) return null;
    var name = m[1].toLowerCase();
    for (var i = 0; i < SECTIONS.length; i++) if (SECTIONS[i].toLowerCase() === name) return SECTIONS[i];
    return null;
  }

  // A typed task's field names (radar-format.md, Fields).
  var FIELD_KEYS = /^(kind|why|matters|ask|who|due|next check|since|moved|blocks|state|link|looks done|kept open|snoozed until|delegated)$/;

  /** Split a document into {section: [{body, fields}]}. A bullet indented deeper than the bullet above
   *  it is a field of that item (a typed task's `- key: value` lines, radar format 2); Google Docs reads
   *  nested bullets back with more spaces and a blank line, so only relative indentation counts. A saved
   *  radar can lose its nesting: a known field at the task's own level is still that task's field. */
  function blocks(text) {
    var out = {}, cur = null, top = null, last = null;
    String(text || "").split(/\r?\n/).forEach(function (raw) {
      var s = sectionOf(raw);
      if (s) { cur = s; out[cur] = out[cur] || []; top = null; last = null; return; }
      var b = /^(\s*)[-*•]\s+(.*)$/.exec(raw);
      if (!cur || !b) return;
      var indent = b[1].length, body = b[2].trim();
      var f = /^([a-z][a-z ]*?):\s*(.*)$/.exec(unescapeMd(body));
      var flat = f && last && TASK_RE.test(last.body) && FIELD_KEYS.test(f[1]);
      if (top !== null && (indent > top || flat)) {
        if (last && f && !(f[1] in last.fields)) last.fields[f[1]] = f[2].trim();
        return;
      }
      top = indent; last = { body: body, fields: {} }; out[cur].push(last);
    });
    return out;
  }
  /** Split a document into {section: [bullet text, ...]} (top-level bullets only). */
  function sections(text) {
    var b = blocks(text), out = {};
    Object.keys(b).forEach(function (k) { out[k] = b[k].map(function (x) { return x.body; }); });
    return out;
  }
  /** `## Priorities` of a config document, in order: ["Launch nuvel 0.5", ...]. */
  function parsePriorities(text) {
    var out = [], inside = false;
    String(text || "").split(/\r?\n/).forEach(function (raw) {
      if (/^\s*#{1,3}\s/.test(raw)) { inside = /^\s*#{1,3}\s*priorities\s*$/i.test(raw); return; }
      var m = inside && /^\s*(?:\d+[.)]|[-*•])\s+(.+?)\s*$/.exec(raw);
      if (m) out.push(stripMd(m[1]));
    });
    return out;
  }
  var WHY_CODES = /^(priority-[1-9]\d*|deadline|asked-you|security|handoff|notice|other)$/;
  function dateOf(v) { var m = /^(\d{4}-\d{2}-\d{2})\b/.exec(String(v || "").trim()); return m ? m[1] : null; }
  /** A typed task's fields -> the model's extra fields (format 2). */
  function typedFields(f) {
    var why = String(f.why || "").toLowerCase().trim();
    var lk = LINK_RE.exec(f.link || ""), ld = f["looks done"], ldl = ld && LINK_RE.exec(ld), ldd = ld && /\((\d{4}-\d{2}-\d{2})\)/.exec(ld);
    var dl = f.delegated && /^(.*?)\s+—\s+follow up (\d{4}-\d{2}-\d{2})/.exec(f.delegated);
    return {
      whyCode: WHY_CODES.test(why) ? why : "other",
      priority: /^priority-(\d+)$/.test(why) ? +why.slice(9) : null,
      matters: f.matters ? stripMd(f.matters) : "",
      ask: f.ask ? stripMd(f.ask).replace(/^["“'«]|["”'»]$/g, "") : "",
      who: f.who ? stripMd(f.who).replace(/\s*<[^<>]*@[^<>]*>\s*/g, " ").trim() : "",  // `Name <address>`: the name shows,
      whoEmail: (/<([^<>\s]+@[^<>\s]+)>/.exec(f.who || "") || [])[1] || null,             // the address is for replies
      due: dateOf(f.due), nextCheck: dateOf(f["next check"]), since: dateOf(f.since), moved: dateOf(f.moved),
      blocks: f.blocks ? stripMd(f.blocks) : "", state: f.state ? stripMd(f.state) : "",
      link: lk ? lk[1] : null,
      looksDone: ld ? { text: stripMd(ld.replace(LINK_RE, "").replace(/\(\d{4}-\d{2}-\d{2}\)/, "").trim()), date: ldd ? ldd[1] : null, link: ldl ? ldl[1] : null } : null,
      keptOpen: dateOf(f["kept open"]), snoozedUntil: dateOf(f["snoozed until"]),
      delegated: dl ? { to: stripMd(dl[1]), followUp: dl[2] } : null
    };
  }

  /** One bullet -> {id, title, fields, link, due, dates}. Free-text fields stay in order. */
  function item(body) {
    var id = null, rest = body, m = TASK_RE.exec(body);
    if (m) { id = "T-" + m[1]; rest = m[2]; }
    var link = null, due = null, dates = [], fields = [], looksDone = null, keptOpen = null, snoozedUntil = null;
    rest.split(/\s+—\s+/).forEach(function (part) {
      var p = part.trim();
      if (!p) return;
      var ld = /^looks done:\s*(.*)$/i.exec(unescapeMd(p));
      if (ld) {  // evidence that the task is finished: the user confirms, the radar never closes it
        var lk = LINK_RE.exec(ld[1]), dm0 = /\((\d{4}-\d{2}-\d{2})\)/.exec(ld[1]);
        looksDone = { text: stripMd(ld[1].replace(LINK_RE, "").replace(/\(\d{4}-\d{2}-\d{2}\)/, "").trim()),
          date: dm0 ? dm0[1] : null, link: lk ? lk[1] : null };
        return;
      }
      var sz = /^snoozed until (\d{4}-\d{2}-\d{2})$/i.exec(p);
      if (sz) { snoozedUntil = sz[1]; return; }
      var ko = /^kept open (\d{4}-\d{2}-\d{2})$/i.exec(p);
      if (ko) { keptOpen = ko[1]; return; }
      var lm = LINK_RE.exec(p);
      if (lm && p.replace(LINK_RE, "").trim() === "") { link = link || lm[1]; return; }
      var dm = DUE_RE.exec(p);
      if (dm && p.replace(DUE_RE, "").trim() === "") { due = dm[1]; return; }
      var only = p.replace(DATE_RE, "").replace(/[^\p{L}]/gu, "");
      var ds = p.match(DATE_RE);
      if (ds && only.length <= 12) { dates = dates.concat(ds); return; }  // "since 2026-10-21", "des del 2026-10-21"
      if (lm) link = link || lm[1];
      fields.push(stripMd(p.replace(LINK_RE, "").trim()));
    });
    return { id: id, title: fields[0] || "", fields: fields.slice(1), link: link, due: due, dates: dates,
      looksDone: looksDone, keptOpen: keptOpen, snoozedUntil: snoozedUntil };
  }

  function isNote(body) { return body.indexOf("—") < 0 && !TASK_RE.test(body); }  // "none", "Cap.", "Res nou…"

  function topicOf(text) {
    var m = /^\[([^\]]+)\]\s*/.exec(text);
    return m ? { topic: m[1], text: text.slice(m[0].length) } : { topic: "", text: text };
  }

  function gmailThreadId(link) {
    if (!/^https:\/\/mail\.google\.com\//.test(link || "")) return null;
    var hex = /#[^/]*\/([0-9a-f]{12,20})(?:[?|&].*)?$/.exec(link);  // "#all/1a2241f4bc5e6eff": already the API's thread id
    if (hex) return hex[1];
    var m = /#[^/]*\/thread-f:(\d+)/.exec(link);
    if (!m || typeof BigInt === "undefined") return null;
    try { return BigInt(m[1]).toString(16); } catch (e) { return null; }
  }

  /** An Outlook message's web link -> the id its connector reads. ItemID is the same id with "/" and "+"
   *  where the connector writes "-" and "_" (tested live 2026-12-10). A conversation id (A?Qk) is not one. */
  function outlookMessageId(link) {
    var m = /^https:\/\/outlook\.(?:live\.com|office\.com|office365\.com|office365\.us)\/[^#]*?[?&]ItemID=([^&#]+)/i.exec(link || "");
    if (!m) return null;
    try { m = decodeURIComponent(m[1]); } catch (e) { return null; }
    var id = m.replace(/\//g, "-").replace(/\+/g, "_");
    return /^[A-Za-z0-9=_-]{40,512}$/.test(id) && !/^A[AQ]Qk/.test(id) ? id : null;
  }

  function hash(s) {  // stable key for items without a task ID (FYI "Got it")
    var h = 5381;
    for (var i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
    return "h" + (h >>> 0).toString(36);
  }

  /** The journal's `Errors:` bullet -> what is wrong with the sources, "" when all is fine. */
  function healthOf(journal) {
    return journal.map(function (b) { var m = /^errors:\s*(.*)$/i.exec(stripMd(b)); return m ? m[1].trim() : ""; })
      .filter(function (e) { return e && !/^(none|cap|ning[uú]n[oa]?)[.!]?$/i.test(e); }).join(" · ");
  }

  /** Newest radar text -> the board's model. `mail`: "outlook" when the page reads Outlook, else Gmail;
   *  a task's threadId is only ever an id that mailbox can open. */
  function parseRadar(text, mail) {
    var threadOf = mail === "outlook" ? outlookMessageId : gmailThreadId;
    var bl = blocks(text), s = sections(text);
    var typed = /^\s*[-*•]\s*format:\s*([2-9]|\d{2,})\s*$/m.test(unescapeMd(String(text || "")));
    var fieldsOf = {};  // bullet body -> its typed fields
    Object.keys(bl).forEach(function (k) { bl[k].forEach(function (x) { if (Object.keys(x.fields).length) fieldsOf[k + "\u0000" + x.body] = x.fields; }); });
    var list = function (name) { return (s[name] || []).filter(function (b) { return !isNote(b) || fieldsOf[name + "\u0000" + b]; }); };
    var todo = [], byId = {}, closed = [], dele = [], info = [], needRank = 0;
    var LOOPS = { owe: "owe", decide: "decide", waiting: "waiting", watching: "watching" };

    /** Format 2: one block per task; its loop is its `kind` field, Needs you now is a ranking. */
    function pushTyped(section, body, f) {
      var it = item(body), tf = typedFields(f), loop = LOOPS[String(f.kind || "").toLowerCase().trim()] ||
        { "Decide": "decide", "I owe": "owe", "Waiting on": "waiting", "Watching": "watching" }[section] || "owe";
      var title = body.replace(TASK_RE, "$2");
      var base = { key: it.id || hash(section + body), id: it.id, typed: true, title: stripMd(title), who: tf.who,
        why: tf.matters, link: tf.link || it.link, threadId: threadOf(tf.link || it.link) };
      Object.keys(tf).forEach(function (k) { if (!(k in base) || base[k] == null || base[k] === "") base[k] = tf[k]; });
      if (section === "Needs you now") base.rank = ++needRank;
      if (byId[base.key]) return;  // listed twice: the checker reports it; the first block wins
      byId[base.key] = base;
      if (loop === "watching") { var t = topicOf(unescapeMd(title)); base.topic = t.topic; base.title = stripMd(t.text); base.detail = tf.matters; info.push(base); return; }
      if (loop === "waiting") { dele.push(base); return; }
      base.kind = section === "Needs you now" ? "needs" : loop; base.loop = loop;
      todo.push(base);
    }

    function push(kind, body) {
      var it = item(body), key = it.id || hash(kind + body);
      if (byId[key]) {  // a task listed in Needs you now and in a loop section is one task
        var seen = byId[key];
        if (!seen.who && kind !== "needs") seen.who = it.fields[0] || "";
        seen.due = seen.due || it.due; seen.link = seen.link || it.link;
        seen.since = seen.since || it.dates[it.dates.length - 1] || null;
        seen.threadId = seen.threadId || threadOf(it.link);
        seen.looksDone = seen.looksDone || it.looksDone;
        seen.snoozedUntil = seen.snoozedUntil || it.snoozedUntil;
        return;
      }
      var who = "", why = "";
      if (kind === "needs") why = it.fields[0] || "";
      else if (kind === "decide") { who = it.fields[0] || ""; why = it.fields.slice(1).join(" — "); }
      else { who = it.fields[0] || ""; why = it.fields.slice(1).join(" — "); }
      var x = { key: key, id: it.id, kind: kind, title: it.title, who: who, why: why, link: it.link,
        due: it.due, since: it.dates[it.dates.length - 1] || null, threadId: threadOf(it.link),
        looksDone: it.looksDone, snoozedUntil: it.snoozedUntil };
      byId[key] = x;
      todo.push(x);
    }
    if (typed) ["Needs you now", "Decide", "I owe", "Waiting on", "Watching"].forEach(function (sec) {
      list(sec).forEach(function (b) { var f = fieldsOf[sec + "\u0000" + b]; if (f && TASK_RE.test(b)) pushTyped(sec, b, f); });
    });
    var done = function (b) { var m = TASK_RE.exec(b); return typed && m && byId["T-" + m[1]]; };
    list("Needs you now").forEach(function (b) { if (!done(b)) push("needs", b); });
    list("Decide").forEach(function (b) { if (!done(b)) push("decide", b); });
    list("I owe").forEach(function (b) { if (!done(b)) push("owe", b); });
    list("Waiting on").forEach(function (b) {
      if (done(b)) return;
      var it = item(b);
      dele.push({ key: it.id || hash("w" + b), id: it.id, title: it.title, who: it.fields[0] || "",
        why: it.fields.slice(1).join(" — "), link: it.link, due: it.due,
        since: it.dates[it.dates.length - 1] || null, threadId: threadOf(it.link), looksDone: it.looksDone,
        snoozedUntil: it.snoozedUntil });
    });
    list("Closed").forEach(function (b) {
      var it = item(b), f = it.fields.slice(), reason = "";
      if (f.length && REASONS.test(f[f.length - 1])) reason = f.pop().toLowerCase();
      var all = b.replace(DUE_RE, "").match(DATE_RE) || [];
      closed.push({ key: it.id || hash("c" + b), id: it.id, title: it.title, who: f[0] || "",
        reason: reason, note: f.slice(1).join(" — "), closedOn: all[all.length - 1] || null, link: it.link });
    });
    list("Watching").filter(function (b) { return !done(b); }).concat((s["Moving"] || []).filter(function (b) { return !/^(none|cap|ninguno|res)\.?$/i.test(b); }))
      .forEach(function (b) {
        var it = item(b), t = topicOf(unescapeMd(it.title));
        info.push({ key: it.id || hash("i" + b), id: it.id, topic: t.topic, title: stripMd(t.text),
          detail: it.fields.join(" — "), link: it.link });
      });
    var today = (s["Today"] || []).filter(function (b) { return !isNote(b); }).map(stripMd);
    var owner = (s["Owner"] || [])[0] || "";
    var head = /^#?\s*Radar · (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})/m.exec(String(text || ""));
    return { format: typed ? 2 : 1, owner: stripMd(owner), todo: todo, dele: dele, closed: closed, info: info, today: today, errors: healthOf(s["Journal"] || []),
      at: head ? head[1] + "T" + head[2] : null };
  }

  /** Newest brief text -> {focus, free:[{from,to,use}]}. */
  function parseBrief(text) {
    var t = String(text || ""), f = /\*\*[^*]+:\*\*\s*(.+)/.exec(t), free = [];
    (sections(t)["Free blocks"] || []).forEach(function (line) {
      var m = /^(\d{1,2}:\d{2})\s*[–-]\s*(\d{1,2}:\d{2})\s*(?:—\s*)?(.*)$/.exec(line);
      if (m) free.push({ from: m[1].padStart(5, "0"), to: m[2].padStart(5, "0"), use: stripMd(m[3] || "") });
    });
    return { focus: f ? stripMd(f[1]) : "", free: free };
  }

  /** Documents of a kind from search results, newest name first, never by returned order. */
  function byName(files, kind) {
    var re = kind === "brief" ? BRIEF_TITLE_RE : kind === "radar log" ? LOG_TITLE_RE : RADAR_TITLE_RE;
    return (files || []).filter(function (f) { return f && re.test(f.title || ""); })
      .sort(function (a, b) { return a.title < b.title ? 1 : a.title > b.title ? -1 : 0; });
  }
  function newest(files, kind) { return byName(files, kind)[0] || null; }

  /** A real radar starts with its `# Radar ·` header; a stub (e.g. only "PLACEHOLDER") does not. */
  function isRadar(text) { return /^\s*#?\s*Radar · \d{4}-\d{2}-\d{2} \d{2}:\d{2}/.test(String(text || "")); }

  /* ---------- `radar log`: what one run changed (radar-format.md). scripts/radar_state.py follows the same rules. ---------- */
  var HEAD_RE = /^\s*#?\s*Radar( log)? · (\d{4}-\d{2}-\d{2} \d{2}:\d{2})(.*)$/;
  var LAYOUT = [["Owner", "## Owner"], ["Journal", "## Journal"], ["Needs you now", "## Needs you now"], ["Decide", "## Decide"],
    ["Today", "## Today"], ["Open loops", "## Open loops"], ["I owe", "### I owe"], ["Waiting on", "### Waiting on"],
    ["Closed", "### Closed (last 14 days)"], ["Moving", "## Moving"], ["Watching", "## Watching"], ["Handoff", "## Handoff"], ["Cursors", "## Cursors"]];
  var TASK_SECTIONS = ["Needs you now", "Decide", "I owe", "Waiting on", "Watching", "Closed"];
  var HANDOFF_RE = /^(?:open|done):\s*(.+?)(?:\s+—.*)?$/;
  function logDoc(text) {
    var t = String(text || "").replace(/\\([\\`*_{}\[\]()#+\-.!<>|])/g, "$1");
    var m = HEAD_RE.exec(t.split(/\r?\n/).filter(function (l) { return l.trim(); })[0] || "");
    return { log: !!(m && m[1]), at: m ? m[2] : "", tail: m ? m[3].trim() : "", s: blocks(t) };
  }
  function isLog(text) { return logDoc(text).log; }
  function taskNo(x) { var m = TASK_RE.exec(x.body); return m ? m[1] : null; }
  function applyLog(st, log) {
    st.at = log.at; st.tail = log.tail;
    ["Journal", "Today", "Moving"].forEach(function (n) { if (log.s[n]) st.s[n] = log.s[n]; });
    TASK_SECTIONS.forEach(function (name) {
      var entering = [];
      (log.s[name] || []).forEach(function (x) {
        var n = taskNo(x); if (n === null) return;  // "none"
        var here = st.s[name] = st.s[name] || [];
        for (var i = 0; i < here.length; i++) if (taskNo(here[i]) === n) { here[i] = x; return; }  // same section: it keeps its place
        TASK_SECTIONS.forEach(function (o) { if (st.s[o]) st.s[o] = st.s[o].filter(function (y) { return taskNo(y) !== n; }); });
        entering.push(x);
      });
      if (!entering.length) return;
      var kept = st.s[name].filter(function (y) { return taskNo(y) !== null || y.body.indexOf("—") >= 0; });
      st.s[name] = name === "Needs you now" ? entering.concat(kept) : kept.concat(entering);
    });
    st.s.Handoff = st.s.Handoff || [];
    (log.s.Handoff || []).forEach(function (x) {
      var m = HANDOFF_RE.exec(x.body); if (!m || m[1].toLowerCase() === "none") return;
      st.s.Handoff = st.s.Handoff.filter(function (y) { var k = HANDOFF_RE.exec(y.body); return !k || (k[1] !== m[1] && k[1] !== "none"); }).concat([x]);
    });
    var cur = st.s.Cursors = st.s.Cursors || [];
    (log.s.Cursors || []).forEach(function (x) {
      var key = x.body.split(":")[0], rest = function (b) { return b.slice(b.indexOf(":") + 1); };
      for (var i = 0; i < cur.length; i++) if (cur[i].body.split(":")[0] === key) {
        if (key === "seen") {
          var ids = (rest(cur[i].body) + "," + rest(x.body)).split(",").map(function (v) { return v.trim(); });
          x = { body: "seen: " + ids.filter(function (v, j) { return v && ids.indexOf(v) === j; }).join(", "), fields: x.fields };
        }
        cur[i] = x; return;
      }
      cur.push(x);
    });
  }
  /** The full radar with every later log applied, oldest first -> the text of one radar. */
  function applyLogs(radar, logs) {
    var st = logDoc(radar);
    var todo = (logs || []).map(logDoc).filter(function (d) { return d.log && d.at > st.at; })
      .sort(function (a, b) { return a.at < b.at ? -1 : a.at > b.at ? 1 : 0; });
    if (!todo.length) return radar;
    todo.forEach(function (d) { applyLog(st, d); });
    var out = [("# Radar · " + st.at + " " + st.tail).trim()];
    LAYOUT.forEach(function (l) {
      var list = st.s[l[0]] || [];
      if (l[0] === "Owner" && !list.length) return;
      if (/^## /.test(l[1])) out.push("");
      out.push(l[1]);
      list.forEach(function (x) { out.push("- " + x.body); Object.keys(x.fields).forEach(function (k) { out.push("  - " + k + ": " + x.fields[k]); }); });
    });
    return out.join("\n") + "\n";
  }

  /** The current picture: the newest real full radar (by name, newest first, skipping stubs: registry-layout
   *  *Finding "the newest"*) with the logs written after it applied. read(id) -> Promise<text>. Resolves {file, text},
   *  `file` being the last document applied, or null when the newest few are all stubs. */
  function newestRadar(files, read) {
    var list = byName(files, "radar").slice(0, 5);
    function withLogs(full, text) {
      var logs = byName(files, "radar log").filter(function (f) { return f.title > full.title; });
      return Promise.all(logs.map(function (f) { return read(f.id); })).then(function (texts) {
        var real = logs.filter(function (f, i) { return isLog(texts[i]); });
        return { file: real[0] || full, text: applyLogs(text, texts) };
      });
    }
    function at(i) {
      if (i >= list.length) return Promise.resolve(null);
      return Promise.resolve(read(list[i].id)).then(function (txt) { return isRadar(txt) ? withLogs(list[i], txt) : at(i + 1); });
    }
    return at(0);
  }

  /** Newest `prepared T-<n>` document per task: {"T-42": file}. */
  function preparedByTask(files) {
    var out = {};
    (files || []).forEach(function (f) {
      var m = PREPARED_TITLE_RE.exec((f && f.title) || "");
      if (m && (!out[m[4]] || out[m[4]].title < f.title)) out[m[4]] = f;
    });
    return out;
  }

  /** A `prepared` document -> {task, kind, subject, draft, notes[]}. */
  function parsePrepared(text) {
    var t = String(text || ""), out = { task: null, kind: "reply", subject: "", draft: "", notes: [] }, cur = null, draft = [];
    t.split(/\r?\n/).forEach(function (raw) {
      var h = /^\s*#{2,3}\s*(.+?)\s*$/.exec(raw);
      if (h && !/^\s*[-*•]\s/.test(raw)) { cur = h[1].toLowerCase(); return; }
      if (cur === null) {
        var kv = /^\s*[-*•]\s+(task|kind):\s*(.+)$/.exec(unescapeMd(raw));
        if (kv) out[kv[1]] = kv[2].trim();
        return;
      }
      if (cur === "subject" && raw.trim() && !out.subject) out.subject = unescapeMd(raw.trim());
      else if (cur === "draft") draft.push(unescapeMd(raw.replace(/^ {2}/, "")));
      else if (cur === "notes") { var b = /^\s*[-*•]\s+(.*)$/.exec(raw); if (b) out.notes.push(stripMd(b[1])); }
    });
    out.draft = draft.join("\n").replace(/^\n+|\n+$/g, "");
    return out;
  }

  /** Newest `lessons` document -> the proposed lessons waiting for the user. */
  function parseLessons(text) {
    var out = { proposed: [] }, cur = null;
    String(text || "").split(/\r?\n/).forEach(function (raw) {
      var h = /^\s*#{1,3}\s*(.+?)\s*$/.exec(raw);
      if (h && !/^\s*[-*•]\s/.test(raw)) { cur = h[1].toLowerCase(); return; }
      var b = /^\s*[-*•]\s+(.*)$/.exec(raw);
      if (cur !== "proposed" || !b) return;
      var m = /^(P-[1-9]\d*)\s+—\s+(.*)$/.exec(unescapeMd(b[1]).trim());
      if (!m) return;
      var parts = m[2].split(/\s+—\s+/), rule = stripMd(parts[0]), scope = "", from = "";
      parts.slice(1).forEach(function (f) {
        var s = /^scope:\s*(.+)$/.exec(f), fr = /^from:\s*(.+)$/.exec(f);
        if (s) scope = s[1].trim(); else if (fr) from = stripMd(fr[1].trim());
      });
      out.proposed.push({ id: m[1], rule: rule, scope: scope, from: from });
    });
    return out;
  }

  function newestLessons(files) {
    return (files || []).filter(function (f) { return /^\d{4}-\d{2}-\d{2} \d{4} lessons$/.test((f && f.title) || ""); })
      .sort(function (a, b) { return a.title < b.title ? 1 : -1; })[0] || null;
  }

  function titleTime(title) {
    var m = RADAR_TITLE_RE.exec(title || "") || BRIEF_TITLE_RE.exec(title || "");
    return m ? m[1] + "T" + m[2] + ":" + m[3] : null;
  }

  /** The handoff document the board writes for "Done" / "Not mine". */
  function handoff(taskId, reason, stamp) {  // reason: "done" | "not mine" | "keep open" | "snooze until YYYY-MM-DD"
    var instruction = reason === "keep open" || /^snooze until /.test(reason) ? reason : "close — " + reason;
    return "# Handoff · " + stamp + "\n\n- instruction: " + instruction + "\n- task: " + taskId +
      "\n- from: dashboard (on behalf of the user)\n";
  }

  /** Read back a task handoff (written here, on another device, or from chat): {task, reason} or null.
   *  reason uses the same words as handoff(): "done" | "not mine" | "keep open" | "snooze until YYYY-MM-DD". */
  function parseHandoff(text) {
    var s = String(text || "").replace(/\\([_*\-])/g, "$1");
    var task = /^\s*[-*]\s*task:\s*(T-\d+)\s*$/mi.exec(s), ins = /^\s*[-*]\s*instruction:\s*(.+?)\s*$/mi.exec(s);
    if (!task || !ins) return null;
    var i = ins[1].toLowerCase(), m;
    if ((m = /^close\s*[—–-]\s*(done|not mine)\b/.exec(i))) return { task: task[1], reason: m[1] };
    if (/^keep open\b/.test(i)) return { task: task[1], reason: "keep open" };
    if ((m = /^snooze until (\d{4}-\d{2}-\d{2})\b/.exec(i))) return { task: task[1], reason: "snooze until " + m[1] };
    if ((m = /^\s*[-*]\s*instruction:\s*delegated to (.+?)\s+[—–-]\s+follow up (\d{4}-\d{2}-\d{2})\s*$/mi.exec(s))) {
      var lk = /^\s*[-*]\s*link:\s*<?(https:\/\/[^\s<>]+)>?\s*$/mi.exec(s);
      return { task: task[1], reason: "delegated", to: m[1], followUp: m[2], link: lk ? lk[1] : null };
    }
    return null;
  }

  /** The handoff the board writes after the user sent a task to someone: the radar moves it to Waiting on. */
  function delegation(taskId, d, stamp) {  // d: {to: "Name <email>", followUp: "YYYY-MM-DD", link}
    return "# Handoff · " + stamp + "\n\n- instruction: delegated to " + String(d.to).replace(/\s+/g, " ") +
      " — follow up " + d.followUp + "\n- task: " + taskId + (d.link ? "\n- link: <" + d.link + ">" : "") +
      "\n- from: dashboard (on behalf of the user)\n";
  }

  /** `- paused: true` in a config document. */
  function isPaused(text) { return /^\s*[-*]\s*paused:\s*true\s*$/mi.test(String(text || "")); }

  /** One cron field ("*", "7", "8-20/2", "*\/30", "1-5", lists) against a number; null if unsupported. */
  function cronField(f, n, lo, hi) {
    var ok = false, bad = false;
    String(f).split(",").forEach(function (part) {
      var m = /^(\*|\d+)(?:-(\d+))?(?:\/(\d+))?$/.exec(part);
      if (!m) { bad = true; return; }
      var a = m[1] === "*" ? lo : +m[1], b = m[2] != null ? +m[2] : (m[1] === "*" || m[3] ? hi : a), st = m[3] ? +m[3] : 1;
      if (n >= a && n <= b && (n - a) % st === 0) ok = true;
    });
    return bad ? null : ok;
  }

  /** Was a scheduled run due in (from, to]? Times are "YYYY-MM-DD HH:MM" in the owner's timezone.
   *  Supports minute, hour and day-of-week fields (day-of-month and month must be "*"); null when it can't tell. */
  function dueBetween(cron, from, to) {
    var f = String(cron || "").trim().split(/\s+/);
    if (f.length !== 5 || f[2] !== "*" || f[3] !== "*" || !(from < to)) return null;
    var day = new Date(from.slice(0, 10) + "T00:00:00Z"), end = to.slice(0, 10);
    for (var guard = 0; guard < 15; guard++) {
      var d = day.toISOString().slice(0, 10);
      if (d > end) return false;
      var dow = cronField(f[4], day.getUTCDay(), 0, 7);
      if (dow === null) return null;
      if (!dow && day.getUTCDay() === 0) dow = cronField(f[4], 7, 0, 7);
      if (dow) for (var hr = 0; hr < 24; hr++) {
        var hOk = cronField(f[1], hr, 0, 23); if (hOk === null) return null; if (!hOk) continue;
        for (var mi = 0; mi < 60; mi++) {
          var mOk = cronField(f[0], mi, 0, 59); if (mOk === null) return null; if (!mOk) continue;
          var at = d + " " + String(hr).padStart(2, "0") + ":" + String(mi).padStart(2, "0");
          if (at > from && at <= to) return true;
        }
      }
      day.setUTCDate(day.getUTCDate() + 1);
    }
    return true;  // more than two weeks without a radar
  }

  /** Notes for `learn` and answers to proposed lessons (handoff-format.md). */
  function note(kind, fields, stamp) {
    // kind: "lesson — keep P-3" | "lesson — drop P-3" | "learn — draft used" | "learn — draft edited"
    var out = "# Handoff · " + stamp + "\n\n- instruction: " + kind;
    if (fields.task) out += "\n- task: " + fields.task;
    out += "\n- from: dashboard (on behalf of the user)\n";
    var cut = function (s) { s = String(s || ""); return s.length > 2000 ? s.slice(0, 2000) + "…" : s; };
    if (fields.prepared != null) out += "\n## Prepared\n\n" + cut(fields.prepared) + "\n";
    if (fields.saved != null) out += "\n## Saved\n\n" + cut(fields.saved) + "\n";
    return out;
  }

  return { sections: sections, blocks: blocks, parsePriorities: parsePriorities, item: item, parseRadar: parseRadar, parseBrief: parseBrief, newest: newest, byName: byName, isRadar: isRadar, applyLogs: applyLogs, newestRadar: newestRadar,
    titleTime: titleTime, handoff: handoff, delegation: delegation, parseHandoff: parseHandoff, noIds: noIds, isPaused: isPaused, dueBetween: dueBetween, preparedByTask: preparedByTask, parsePrepared: parsePrepared,
    parseLessons: parseLessons, newestLessons: newestLessons, note: note, gmailThreadId: gmailThreadId, outlookMessageId: outlookMessageId, hash: hash };
});
