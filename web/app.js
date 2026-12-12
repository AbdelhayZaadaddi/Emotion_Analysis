const $ = s => document.querySelector(s);
const EMOTIONS = ["Joy", "Love", "Surprise", "Sadness", "Anger", "Fear"];
const ICONS = {Joy:"😊", Love:"❤️", Surprise:"😲", Sadness:"😢", Anger:"😡", Fear:"😨"};
const NEGATIVE = ["Sadness", "Anger", "Fear"];
const pct = v => Math.round(v * 100) + "%";
let info, csv = null, results = [], filter = "All", topic = null;

// Build elements with textContent only, so review text can never run as HTML.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "style") node.style.cssText = value; else node[key] = value;
  }
  node.append(...children);
  return node;
}

async function api(path, body) {
  const response = await fetch("/api/" + path, body && {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (!response.ok) throw new Error(`The server answered ${response.status}.`);
  return response.json();
}

document.querySelectorAll("nav button").forEach(button => button.onclick = () => {
  document.querySelectorAll("nav button, .view").forEach(n => n.classList.remove("on"));
  button.classList.add("on");
  $("#" + button.dataset.view).classList.add("on");
});

// ---------- CSV ----------
function parseCSV(text) {
  text = text.replace(/^﻿/, "");
  const header = text.split("\n")[0];
  const sep = [",", ";", "\t"].sort((a, b) => header.split(b).length - header.split(a).length)[0];
  const rows = [[""]];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i], row = rows[rows.length - 1];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { row[row.length - 1] += '"'; i++; }
      else if (c === '"') quoted = false;
      else row[row.length - 1] += c;
    } else if (c === '"' && row[row.length - 1] === "") quoted = true;
    else if (c === sep) row.push("");
    else if (c === "\n") rows.push([""]);
    else if (c !== "\r") row[row.length - 1] += c;
  }
  return rows.filter(r => r.some(v => v.trim()));
}

async function loadFile(file) {
  if (!file) return;
  csv = parseCSV(await file.text());
  if (csv.length < 2) { csv = null; $("#status").textContent = "That file has no rows under its header."; return; }
  const [header, ...rows] = csv;
  const length = i => rows.reduce((sum, r) => sum + (r[i] || "").length, 0);
  const longest = header.map((_, i) => i).sort((a, b) => length(b) - length(a))[0];
  $("#column").replaceChildren(...header.map((name, i) => el("option", {value: i, textContent: name, selected: i === longest})));
  $("#columnBox").hidden = false;
  $("#paste").value = "";
  $("#status").textContent = `${file.name}: ${rows.length} rows ready.`;
}

$("#file").onchange = e => loadFile(e.target.files[0]);
$("#drop").ondragover = e => { e.preventDefault(); $("#drop").classList.add("over"); };
$("#drop").ondragleave = () => $("#drop").classList.remove("over");
$("#drop").ondrop = e => { e.preventDefault(); $("#drop").classList.remove("over"); loadFile(e.dataTransfer.files[0]); };
function clearFile() { csv = null; $("#columnBox").hidden = true; $("#file").value = ""; }
$("#paste").oninput = clearFile;
$("#sample").onclick = () => {
  clearFile();
  csv = [["date", "review"], ...info.sample];
  $("#column").replaceChildren(el("option", {value: 1, textContent: "review"}));
  $("#paste").value = info.sample.map(r => r[1]).join("\n");
  $("#run").click();
};

$("#run").onclick = async () => {
  const dateColumn = csv ? findDates(csv) : -1;
  const all = csv
    ? csv.slice(1).map(r => ({text: r[$("#column").value] || "", date: dateColumn < 0 ? null : parseDate(r[dateColumn])}))
    : $("#paste").value.split("\n").map(text => ({text, date: null}));
  const items = all.map(x => ({...x, text: x.text.trim()})).filter(x => x.text).slice(0, 2000);
  const texts = items.map(x => x.text);
  if (!texts.length) { $("#status").textContent = "Add some reviews first."; return; }
  $("#run").disabled = true;
  $("#report").hidden = true;
  results = [];
  try {
    for (let i = 0; i < texts.length; i += 20) {
      $("#status").textContent = `Reading review ${i + 1} of ${texts.length}…`;
      results.push(...await api("reviews", {texts: texts.slice(i, i + 20)}));
    }
    results.forEach((r, i) => r.date = items[i].date);
    filter = "All";
    topic = null;
    report();
    $("#status").textContent = all.length > 2000 ? "Only the first 2,000 reviews were read." : "";
  } catch (error) {
    $("#status").textContent = "Analysis failed: " + error.message;
  }
  $("#run").disabled = false;
};

const kind = r => r.mixed ? "Mixed" : NEGATIVE.includes(r.emotion) ? "Negative" : r.emotion === "Surprise" ? "Surprise" : "Positive";
const main = r => r.mixed ? r.mixed.negative : r.emotion;

function report() {
  const read = results.filter(r => !r.error);
  if (!read.length) { $("#status").textContent = "No readable English text was found."; return; }
  $("#report").hidden = false;
  const count = name => read.filter(r => main(r) === name).length;
  $("#spectrum").replaceChildren(...EMOTIONS.filter(count).map(n =>
    el("i", {title: `${n}: ${count(n)}`, style: `flex:${count(n)} 1 0;background:var(--${n})`})));
  $("#legend").replaceChildren(...EMOTIONS.map(n =>
    el("span", {}, el("b", {style: `background:var(--${n})`}), `${n} ${count(n)}`)));
  const share = k => pct(read.filter(r => kind(r) === k).length / read.length);
  const unsure = read.filter(r => !r.mixed && r.confidence !== null && r.confidence < .6).length;
  $("#stats").replaceChildren(...[[read.length, "reviews read"], [share("Positive"), "positive"],
    [share("Negative"), "negative"], [share("Mixed"), "good and bad points"], [unsure, "to check by hand"]]
    .map(([value, label]) => el("div", {}, el("strong", {textContent: value}), el("span", {textContent: label}))));
  summary(read);
  topics(read);
  priority(read);
  trend(read);
  grid(read);
  list();
}

function topicCounts(read) {
  const counts = {};
  read.forEach(r => r.topics.forEach(t => {
    counts[t.topic] ??= {name: t.topic, total: 0, negative: 0, positive: 0, other: 0, emotions: {}};
    const c = counts[t.topic];
    c.total++; c[t.mood]++;
    if (t.mood === "negative") c.emotions[t.emotion] = (c.emotions[t.emotion] || 0) + 1;
  }));
  return Object.values(counts).sort((a, b) => b.negative - a.negative || b.total - a.total);
}

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// Sentences written from the counts, so every statement can be checked in the list.
function summary(read) {
  const all = topicCounts(read);
  const unhappy = read.filter(r => ["Negative", "Mixed"].includes(kind(r))).length;
  const lines = [`${unhappy} of ${plural(read.length, "review")} contain something negative.`];
  const worst = all.filter(c => c.negative).slice(0, 2);
  if (worst.length) lines.push("Most complaints are about " + worst.map(c => {
    const feeling = Object.keys(c.emotions).sort((a, b) => c.emotions[b] - c.emotions[a])[0];
    return `${c.name.toLowerCase()} (${c.negative} of ${plural(c.total, "mention")}, mostly ${feeling.toLowerCase()})`;
  }).join(" and ") + ".");
  const best = all.filter(c => c.positive > c.negative).sort((a, b) => b.positive - a.positive)[0];
  if (best) lines.push(`Customers are happiest about ${best.name.toLowerCase()} (${best.positive} of ${plural(best.total, "mention")} positive).`);
  const none = read.filter(r => !r.topics.length).length;
  if (none) lines.push(`${plural(none, "review")} did not match any topic.`);
  if (read.length < 20) lines.push("This is a very small sample, so treat it with caution.");
  $("#summary").replaceChildren(...lines.map(line => el("p", {textContent: line})));
}

function topics(read) {
  const all = topicCounts(read);
  if (!all.length) { $("#topics").textContent = "No known topic was mentioned."; return; }
  $("#topics").replaceChildren(...all.map(c => el("button", {
    className: "topic" + (c.name === topic ? " on" : ""),
    onclick: () => { topic = topic === c.name ? null : c.name; filter = "All"; topics(read); list(); }},
    el("strong", {textContent: c.name}),
    el("span", {className: "split"}, ...[["negative", "Anger"], ["other", "Mixed"], ["positive", "Joy"]]
      .filter(([m]) => c[m]).map(([m, color]) => el("i", {title: `${c[m]} ${m}`, style: `flex:${c[m]};background:var(--${color})`}))),
    el("small", {textContent: `${c.negative} negative · ${c.positive} positive` + (c.other ? ` · ${c.other} other` : "")}))));
}

function shown() {
  const read = results.filter(r => !r.error);
  const order = r => kind(r) === "Negative" ? 0 : kind(r) === "Mixed" ? 1 : 2;
  return read.filter(r => (filter === "All" || kind(r) === filter) && (!topic || r.topics.some(t => t.topic === topic))).sort((a, b) => order(a) - order(b));
}

function list() {
  $("#filters").replaceChildren(...["All", "Negative", "Mixed", "Positive", "Surprise"].map(name =>
    el("button", {textContent: name, className: name === filter ? "on" : "", onclick: () => { filter = name; list(); }})));
  $("#list").replaceChildren(...shown().map(r => {
    const tag = r.mixed ? `${ICONS[r.mixed.positive]}${ICONS[r.mixed.negative]} Mixed` : `${ICONS[r.emotion]} ${r.emotion}`;
    const score = r.mixed || r.confidence === null ? "" : pct(r.confidence);
    return el("div", {className: "row", style: `--c:var(--${r.mixed ? "Mixed" : r.emotion})`},
      el("span", {className: "tag", textContent: tag}),
      el("span", {}, r.text, ...r.topics.map(t => el("em", {className: "chip", textContent: t.topic}))),
      el("span", {className: "score", textContent: score}));
  }));
}

$("#export").onclick = () => {
  // A cell starting with = + - @ would run as a formula in a spreadsheet.
  const cell = v => `"${String(v).replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"`;
  const lines = [["review", "emotion", "mixed_with", "confidence", "topics"], ...shown().map(r =>
    [r.text, main(r), r.mixed ? r.mixed.positive : "", r.mixed ? r.mixed.confidence : r.confidence ?? "",
     r.topics.map(t => `${t.topic} (${t.mood})`).join("; ")])];
  const blob = new Blob(["﻿" + lines.map(l => l.map(cell).join(",")).join("\n")], {type: "text/csv"});
  el("a", {href: URL.createObjectURL(blob), download: "feedback_emotions.csv"}).click();
};

// ---------- Analytics ----------
// Accepts 2026-12-31 or 31/12/2026 (day first). Anything else is not a date.
function parseDate(value = "") {
  let m = value.trim().match(/^(\d{4})-(\d{1,2})-(\d{1,2})/), y, month, day;
  if (m) [, y, month, day] = m.map(Number);
  else if ((m = value.trim().match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})/))) [, day, month, y] = m.map(Number);
  else return null;
  const date = new Date(Date.UTC(y, month - 1, day));
  return date.getUTCDate() === day && date.getUTCMonth() === month - 1 ? date : null;
}

function findDates([header, ...rows]) {
  return header.findIndex((_, i) => rows.filter(r => parseDate(r[i])).length >= rows.length * .8);
}

function priority(read) {
  const worst = topicCounts(read).filter(c => c.negative).slice(0, 3);
  if (!worst.length) { $("#priority").textContent = "No complaint was found in a known topic."; return; }
  $("#priority").replaceChildren(...worst.map((c, i) => {
    const complaints = read.filter(r => r.topics.some(t => t.topic === c.name && t.mood === "negative"));
    const quote = complaints.sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0))[0];
    return el("div", {className: "todo"},
      el("span", {className: "rank", textContent: i + 1}),
      el("strong", {textContent: c.name}),
      el("span", {textContent: `${plural(c.negative, "complaint")} · ${pct(c.negative / c.total)} of its mentions`}),
      el("q", {textContent: quote.text}));
  }));
}

function trend(read) {
  const dated = read.filter(r => r.date).sort((a, b) => a.date - b.date);
  if (dated.length < 2) {
    $("#trend").replaceChildren(el("p", {className: "note", textContent: "Upload a CSV with a date column (2026-12-31 or 31/12/2026) to see the trend."}));
    return;
  }
  const byMonth = dated.at(-1).date - dated[0].date > 90 * 864e5;
  const key = d => {
    if (byMonth) return d.toISOString().slice(0, 7);
    const monday = new Date(d);
    monday.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7);
    return monday.toISOString().slice(0, 10);
  };
  const periods = {};
  dated.forEach(r => (periods[key(r.date)] ??= []).push(r));
  const shownPeriods = Object.entries(periods).slice(-12);
  const columns = shownPeriods.map(([name, group]) => {
    const count = kinds => group.filter(r => kinds.includes(kind(r))).length;
    const parts = [["Negative", "Anger", count(["Negative"])], ["Mixed", "Mixed", count(["Mixed"])],
                   ["Positive or surprise", "Joy", count(["Positive", "Surprise"])]].filter(p => p[2]);
    return el("div", {className: "period"},
      el("b", {textContent: pct(count(["Negative", "Mixed"]) / group.length)}),
      el("div", {className: "column"}, ...parts.map(([label, color, n]) =>
        el("i", {title: `${label}: ${n}`, style: `height:${n / group.length * 100}%;background:var(--${color})`}))),
      el("small", {textContent: (byMonth ? name : "week of " + name.slice(5)) + ` (${group.length})`}));
  });
  $("#trend").replaceChildren(el("div", {className: "columns"}, ...columns),
    el("p", {className: "note", textContent: "Percentage: reviews with something negative. Red negative, grey mixed, yellow positive or surprise. Review count in brackets; few reviews make a percentage unreliable."}));
}

function grid(read) {
  const all = topicCounts(read);
  if (!all.length) { $("#grid").textContent = "No known topic was mentioned."; return; }
  const found = (name, emotion) => read.filter(r => r.topics.some(t => t.topic === name && t.emotion === emotion)).length;
  const most = Math.max(...all.flatMap(c => EMOTIONS.map(e => found(c.name, e))), 1);
  $("#grid").replaceChildren(el("table", {},
    el("tr", {}, el("th"), ...EMOTIONS.map(e => el("th", {textContent: `${ICONS[e]} ${e}`}))),
    ...all.map(c => el("tr", {}, el("th", {textContent: c.name}), ...EMOTIONS.map(e => {
      const n = found(c.name, e);
      return el("td", {textContent: n || "", style: `background:color-mix(in srgb,var(--${e}) ${Math.round(n / most * 60)}%,var(--bg))`});
    })))));
}

// ---------- One sentence ----------
$("#go").onclick = async () => {
  $("#go").disabled = true;
  try {
    const r = await api("analyze", {text: $("#one").value});
    $("#detail").replaceChildren();
    if (r.error) { $("#verdict").replaceChildren(el("p", {textContent: r.error})); }
    else showOne(r);
  } catch (error) {
    $("#verdict").replaceChildren(el("p", {textContent: "Analysis failed: " + error.message}));
  }
  $("#go").disabled = false;
};

function showOne(r) {
  const m = r.mixed, name = m ? "Mixed" : r.emotion;
  $("#verdict").style.cssText = `--c:var(--${name});background:color-mix(in srgb,var(--${name}) 10%,white)`;
  $("#verdict").replaceChildren(
    el("div", {style: "font-size:64px", textContent: m ? ICONS[m.positive] + ICONS[m.negative] : ICONS[r.emotion]}),
    el("h3", {textContent: name}),
    el("p", {textContent: m ? `${m.positive} and ${m.negative}` : r.confidence === null ? "" : `${pct(r.confidence)} confidence`}));
  const card = (title, ...nodes) => el("div", {className: "card"}, el("h2", {textContent: title}), ...nodes);
  if (r.parts.length) $("#detail").append(card("Part by part", el("div", {className: "list"}, ...r.parts.filter(p => !p.error).map(p =>
    el("div", {className: "row", style: `--c:var(--${p.emotion})`},
      el("span", {className: "tag", textContent: `${ICONS[p.emotion]} ${p.emotion}`}), el("span", {textContent: p.text}),
      el("span", {className: "score", textContent: p.confidence === null ? "" : pct(p.confidence)}))))));
  if (r.words) $("#detail").append(card(`Words behind “${m ? `${m.positive}” and “${m.negative}` : r.emotion}” (estimate)`, el("p", {}, ...r.words.flatMap(([word, s, emotion]) =>
    [el("span", {className: "word", textContent: word,
      style: s > .15 ? `background:color-mix(in srgb,var(--${emotion}) ${Math.round(Math.min(s, 1) * 55)}%,transparent)` : ""}), " "]))));
  if (r.scores) $("#detail").append(card(m ? "All emotions (average of the parts)" : "All emotions",
    ...Object.entries(r.scores).sort((a, b) => b[1] - a[1]).map(([n, v]) => el("div", {className: "bar", style: `--c:var(--${n})`},
      el("span", {textContent: n}), el("div", {}, el("i", {style: `width:${v * 100}%`})), el("span", {textContent: pct(v)})))));
}

// ---------- Model ----------
function model() {
  const r = info.results;
  if (!r) { $("#metrics").textContent = "No DistilBERT results file found."; return; }
  const stat = (value, label) => el("div", {}, el("strong", {textContent: pct(value)}), el("span", {textContent: label}));
  const names = Object.keys(r.per_emotion);
  const rows = r.confusion_matrix.map((row, i) => {
    const total = row.reduce((a, b) => a + b, 0);
    return el("tr", {}, el("th", {textContent: names[i]}), ...row.map(v => el("td", {textContent: v,
      style: `background:color-mix(in srgb,#2e9e6b ${Math.round(v / total * 85)}%,#f6f3ee)`})));
  });
  $("#metrics").replaceChildren(
    el("div", {className: "card"}, el("div", {className: "stats", style: "border:0;padding:0"},
      stat(r.test.accuracy, "test accuracy"), stat(r.test.macro_f1, "test macro F1"),
      stat(r.reddit_unseen.accuracy, "unseen Reddit comments"), stat(r.negation.accuracy, "new negation sentences (weak)"))),
    el("div", {className: "card", style: "margin-top:20px"}, el("h2", {textContent: "Score per emotion (F1, test)"}),
      ...names.map(n => el("div", {className: "bar", style: `--c:var(--${n})`}, el("span", {textContent: n}),
        el("div", {}, el("i", {style: `width:${r.per_emotion[n]["f1-score"] * 100}%`})),
        el("span", {textContent: pct(r.per_emotion[n]["f1-score"])})))),
    el("div", {className: "card", style: "margin-top:20px;overflow:auto"},
      el("h2", {textContent: "True emotion (rows) and prediction (columns)"}),
      el("table", {}, el("tr", {}, el("th"), ...names.map(n => el("th", {textContent: n}))), ...rows)),
    el("p", {style: "margin-top:20px;color:var(--muted)",
      textContent: "Not trained on product reviews, and it has no neutral answer. Check important results by hand."}));
}

api("info").then(data => {
  info = data;
  $("#badge").textContent = data.model === "DistilBERT" ? "● DistilBERT" : "⚠ backup SVM model";
  model();
}).catch(error => $("#badge").textContent = error.message);
