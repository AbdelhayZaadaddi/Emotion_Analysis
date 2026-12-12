const $ = s => document.querySelector(s);
const EMOTIONS = ["Joy", "Love", "Surprise", "Sadness", "Anger", "Fear"];
const NEGATIVE = ["Sadness", "Anger", "Fear"];
const pct = v => Math.round(v * 100) + "%";
let info, csv = null, results = [], filter = "All", topic = null, phrase = null, page = 0;
const PAGE_SIZE = 10;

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

// Folds the input away so the report is what you see
function fold(on, label = "") {
  $("#drop").classList.toggle("collapsed", on);
  if (label) $("#foldedText").textContent = label;
}
$("#expand").onclick = () => fold(false);

function progress(done, total) {
  const percent = Math.round(done / total * 100);
  $("#overlay").hidden = false;
  $("#progress").ariaValueNow = percent;
  $("#progress i").style.width = percent + "%";
  $("#progressText").textContent = `${done} of ${total} analyzed (${percent}%)`;
}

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
  fold(false);  // a file dropped on the folded box must be visible
  csv = parseCSV(await file.text());
  if (csv.length < 2) { csv = null; $("#status").textContent = "That file has no rows under its header."; return; }
  const [header, ...rows] = csv;
  const length = i => rows.reduce((sum, r) => sum + (r[i] || "").length, 0);
  const longest = header.map((_, i) => i).sort((a, b) => length(b) - length(a))[0];
  $("#column").replaceChildren(...header.map((name, i) => el("option", {value: i, textContent: name, selected: i === longest})));
  $("#columnBox").hidden = false;
  preview(header, rows);
  $("#paste").value = "";
  $("#status").textContent = `${file.name}: ${rows.length} rows ready.`;
}

// First five columns and rows, so the user can check the file was read correctly
function preview(header, rows) {
  const names = header.slice(0, 5);
  const line = (tag, row) => el("tr", {}, ...names.map((_, i) => el(tag, {textContent: row[i] || "", className: (row[i] || "").length > 60 ? "long" : ""})));
  $("#preview").replaceChildren(el("table", {}, line("th", header), ...rows.slice(0, 5).map(r => line("td", r))),
    el("p", {className: "note", textContent: `First ${Math.min(5, rows.length)} of ${rows.length} rows, ${names.length} of ${header.length} columns.`}));
  $("#preview").hidden = false;
}

$("#file").onchange = e => loadFile(e.target.files[0]);
$("#drop").ondragover = e => { e.preventDefault(); $("#drop").classList.add("over"); };
$("#drop").ondragleave = () => $("#drop").classList.remove("over");
$("#drop").ondrop = e => { e.preventDefault(); $("#drop").classList.remove("over"); loadFile(e.dataTransfer.files[0]); };
function clearFile() { csv = null; $("#columnBox").hidden = true; $("#preview").hidden = true; $("#file").value = ""; }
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
  $("#status").textContent = "";
  document.querySelectorAll("header, main").forEach(n => n.inert = true);  // no clicks behind the overlay
  $("#report").hidden = true;
  results = [];
  try {
    $("#status").textContent = "";
    progress(0, texts.length);
    const model = $("#modelChoice").value;
    // Small groups, so the bar moves often
    for (let i = 0; i < texts.length; i += 5) {
      results.push(...await api("reviews", {texts: texts.slice(i, i + 5), model}));
      progress(results.length, texts.length);
    }
    results.forEach((r, i) => r.date = items[i].date);
    filter = "All";
    topic = null;
    phrase = null;
    page = 0;
    report();
    $("#modelNote").hidden = false;
    $("#modelNote").textContent = model === "SVM"
      ? "Analyzed with SVM. It gives no confidence, so mixed reviews are not detected and nothing is flagged to check by hand."
      : `Analyzed with ${model}.`;
    if (!$("#report").hidden) fold(true, `${plural(results.length, "review")} analyzed`);
    if (all.length > 2000) $("#status").textContent = "Only the first 2,000 reviews were read.";
  } catch (error) {
    $("#status").textContent = "Analysis failed: " + error.message;
  }
  $("#overlay").hidden = true;
  document.querySelectorAll("header, main").forEach(n => n.inert = false);
  $("#run").disabled = false;
};

const kind = r => r.mixed ? "Mixed" : NEGATIVE.includes(r.emotion) ? "Negative" : r.emotion === "Surprise" ? "Surprise" : "Positive";
const main = r => r.mixed ? r.mixed.negative : r.emotion;
const LABELS = {DistilBERT: "DistilBERT (more accurate)", SVM: "SVM (faster, no confidence)"};

function report() {
  const read = results.filter(r => !r.error);
  if (!read.length) { $("#status").textContent = "No readable English text was found."; return; }
  $("#report").hidden = false;
  const count = name => read.filter(r => main(r) === name).length;
  overview(read, count);
  const share = k => pct(read.filter(r => kind(r) === k).length / read.length);
  const unsure = read.filter(r => !r.mixed && r.confidence !== null && r.confidence < .6).length;
  $("#stats").replaceChildren(...[[read.length, "reviews read"], [share("Positive"), "positive"],
    [share("Negative"), "negative"], [share("Mixed"), "good and bad points"], [read.some(r => r.confidence !== null) ? unsure : "n/a", "to check by hand"]]
    .map(([value, label]) => el("div", {}, el("strong", {textContent: value}), el("span", {textContent: label}))));
  summary(read);
  topics(read);
  priority(read);
  changes(read);
  causes(read);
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
    onclick: () => { topic = topic === c.name ? null : c.name; filter = "All"; phrase = null; page = 0; topics(read); list(); }},
    el("strong", {textContent: c.name}),
    el("span", {className: "split"}, ...[["negative", "Anger"], ["other", "Mixed"], ["positive", "Joy"]]
      .filter(([m]) => c[m]).map(([m, color]) => el("i", {title: `${c[m]} ${m}`, style: `flex:${c[m]};background:var(--${color})`}))),
    el("small", {textContent: `${c.negative} negative · ${c.positive} positive` + (c.other ? ` · ${c.other} other` : "")}))));
}

function shown() {
  const read = results.filter(r => !r.error);
  const order = r => kind(r) === "Negative" ? 0 : kind(r) === "Mixed" ? 1 : 2;
  return read.filter(r => (filter === "All" || kind(r) === filter) && (!topic || r.topics.some(t => t.topic === topic && (!phrase || t.words.includes(phrase))))).sort((a, b) => order(a) - order(b));
}

function list() {
  $("#filters").replaceChildren(...["All", "Negative", "Mixed", "Positive", "Surprise"].map(name =>
    el("button", {textContent: name, className: name === filter ? "on" : "", onclick: () => { filter = name; phrase = null; page = 0; list(); }})),
    ...(phrase ? [el("button", {className: "on", textContent: `"${phrase}" in ${topic.toLowerCase()} · clear`,
      onclick: () => { phrase = topic = null; page = 0; topics(results.filter(r => !r.error)); list(); }})] : []));
  const rows = shown();
  pages(rows.length);
  $("#list").replaceChildren(...rows.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map(r => {
    const tag = r.mixed ? "Mixed" : r.emotion;
    const score = r.mixed || r.confidence === null ? "" : pct(r.confidence);
    return el("div", {className: "row", style: `--c:var(--${r.mixed ? "Mixed" : r.emotion})`},
      el("span", {className: "tag", textContent: tag}),
      el("span", {}, r.text, ...r.topics.map(t => el("em", {className: "chip", textContent: t.topic}))),
      el("span", {className: "score", textContent: score}));
  }));
}

function pages(total) {
  const count = Math.ceil(total / PAGE_SIZE);
  $("#pages").hidden = count < 2;
  const go = (label, step, disabled) => el("button", {className: "btn ghost", textContent: label, disabled,
    onclick: () => { page += step; list(); $("#filters").scrollIntoView({block: "center"}); }});
  $("#pages").replaceChildren(go("← Previous", -1, page === 0),
    el("span", {textContent: `${page * PAGE_SIZE + 1}–${Math.min((page + 1) * PAGE_SIZE, total)} of ${total} · page ${page + 1} of ${count}`}),
    go("Next →", 1, page >= count - 1));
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
function overview(read, count) {
  // Donut: how many reviews are positive, negative, mixed or surprised
  const groups = [["Positive", "Joy"], ["Negative", "Anger"], ["Mixed", "Mixed"], ["Surprise", "Surprise"]]
    .map(([name, color]) => ({name, color, n: read.filter(r => kind(r) === name).length}));
  let angle = 0;
  const slices = groups.filter(g => g.n).map(g => {
    const start = angle;
    angle += g.n / read.length * 360;
    return `var(--${g.color}) ${start}deg ${angle}deg`;
  });
  $("#donut").style.background = `conic-gradient(${slices.join(",")})`;
  $("#donut").ariaLabel = groups.map(g => `${g.name}: ${g.n}`).join(", ");
  $("#donut").replaceChildren(el("div", {}, el("strong", {textContent: read.length}), el("small", {textContent: "reviews"})));
  $("#legend").replaceChildren(...groups.map(g =>
    el("span", {}, el("b", {style: `background:var(--${g.color})`}), `${g.name} ${pct(g.n / read.length)}`)));

  // Columns: number of reviews for each emotion
  const most = Math.max(...EMOTIONS.map(count), 1);
  $("#emotionChart").replaceChildren(...EMOTIONS.map(name => el("div", {className: "period"},
    el("b", {textContent: count(name)}),
    el("div", {className: "column"}, el("i", {style: `height:${count(name) / most * 100}%;background:var(--${name});border-radius:8px 8px 0 0`})),
    el("small", {textContent: name}))));
}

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

// Compares the latest stretch of time with the one just before it
function changes(read) {
  const note = textContent => el("p", {className: "note", textContent});
  const dated = read.filter(r => r.date).sort((a, b) => a.date - b.date);
  const DAY = 864e5;
  const span = dated.length ? (dated.at(-1).date - dated[0].date) / DAY + 1 : 0;
  if (span < 14) {
    $("#changes").replaceChildren(note("Needs a date column covering at least two weeks."));
    return;
  }
  const days = span >= 60 ? 30 : Math.floor(span / 2);
  const end = +dated.at(-1).date;
  const after = dated.filter(r => r.date > end - days * DAY);
  const before = dated.filter(r => r.date > end - 2 * days * DAY && r.date <= end - days * DAY);
  if (!before.length) {
    $("#changes").replaceChildren(note("There are no reviews in the earlier period to compare with."));
    return;
  }
  const negative = r => ["Negative", "Mixed"].includes(kind(r));
  const share = (group, test) => group.filter(test).length / group.length;
  const about = name => r => r.topics.some(t => t.topic === name && t.mood === "negative");
  const rows = [["All reviews with something negative", negative],
    ...topicCounts([...before, ...after]).filter(c => c.negative).map(c => [`Complaints about ${c.name.toLowerCase()}`, about(c.name)])]
    .map(([label, test]) => ({label, test, was: share(before, test), now: share(after, test)}));
  rows.splice(1, rows.length, ...rows.slice(1).sort((a, b) => (b.now - b.was) - (a.now - a.was)));

  $("#changes").replaceChildren(
    note(`Last ${days} days (${plural(after.length, "review")}) compared with the ${days} days before (${plural(before.length, "review")}).`),
    ...rows.map(row => {
      const points = Math.round((row.now - row.was) * 100);
      const [word, tone] = points > 0 ? [`up ${points} points`, "worse"] : points < 0 ? [`down ${-points} points`, "better"] : ["no change", ""];
      return el("div", {className: "change"}, el("span", {textContent: row.label}),
        el("span", {textContent: `${pct(row.was)} → ${pct(row.now)}  (${before.filter(row.test).length} → ${after.filter(row.test).length})`}),
        el("b", {className: tone, textContent: word}));
    }),
    ...(Math.min(before.length, after.length) < 10 ? [note("Fewer than 10 reviews in one period, so do not read much into these changes.")] : []));
}

// The phrases that come back most often in the complaints about each topic
function causes(read) {
  const blocks = topicCounts(read).filter(c => c.negative).map(c => {
    const count = {};
    read.forEach(r => r.topics.filter(t => t.topic === c.name).forEach(t =>
      t.words.forEach(w => count[w] = (count[w] || 0) + 1)));
    let words = Object.entries(count).filter(([, n]) => n > 1)
      .sort((a, b) => b[1] - a[1] || b[0].split(" ").length - a[0].split(" ").length);
    // "life" adds nothing when "battery life" appears as often
    words = words.filter(([w, n]) => !words.some(([other, m]) =>
      other !== w && m >= n && other.split(" ").includes(w))).slice(0, 5);
    const rows = words.map(([w, n]) => el("button", {className: "phrase",
      onclick: () => {
        phrase = w; topic = c.name; filter = "All"; page = 0;
        topics(read); list();
        $("#filters").scrollIntoView({behavior: "smooth", block: "start"});
      }},
      el("span", {textContent: w}), el("b", {textContent: n}),
      el("i", {}, el("u", {style: `width:${Math.min(n / c.negative, 1) * 100}%`}))));
    return el("div", {className: "cause"},
      el("h3", {textContent: c.name}), el("small", {textContent: plural(c.negative, "complaint")}),
      ...(rows.length ? rows : [el("p", {className: "note", textContent: "Nothing comes back in more than one complaint."})]));
  });
  $("#causes").replaceChildren(
    ...(blocks.length ? [el("div", {className: "causes"}, ...blocks)] : [el("p", {className: "note", textContent: "No complaint was found in a known topic."})]),
    el("p", {className: "note", textContent: "Number of complaints using each phrase. Click one to read those reviews."}));
}

$("#print").onclick = () => {
  $("#printMeta").textContent = `${plural(results.filter(r => !r.error).length, "review")} · printed ${new Date().toLocaleDateString("en-GB", {dateStyle: "long"})}`;
  window.print();
};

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
  const lines = [["Negative", "Anger", ["Negative"]], ["Mixed", "Mixed", ["Mixed"]],
                 ["Positive or surprise", "Joy", ["Positive", "Surprise"]]];
  const data = shownPeriods.map(([name, group]) => ({
    label: byMonth
      ? new Date(name + "-01").toLocaleDateString("en-GB", {month: "short", year: "numeric", timeZone: "UTC"})
      : new Date(name).toLocaleDateString("en-GB", {day: "numeric", month: "short", timeZone: "UTC"}),
    total: group.length,
    values: lines.map(([, , kinds]) => group.filter(r => kinds.includes(kind(r))).length / group.length)
  }));
  lineChart(data, lines, byMonth);
}

function svg(tag, attrs = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

function lineChart(data, lines, byMonth) {
  const W = 900, H = 320, left = 46, right = 20, top = 16, bottom = 46;
  const step = (W - left - right) / data.length;
  const x = i => left + step * (i + .5);
  const y = v => top + (1 - v) * (H - top - bottom);
  const text = (content, attrs) => svg("text", {fill: "var(--muted)", "font-size": 13, ...attrs}, content);

  const axes = [0, .25, .5, .75, 1].flatMap(v => [
    svg("line", {x1: left, x2: W - right, y1: y(v), y2: y(v), stroke: "var(--line)"}),
    text(pct(v), {x: left - 8, y: y(v) + 4, "text-anchor": "end"})]);
  const labels = data.flatMap((d, i) => [
    text(d.label, {x: x(i), y: H - 24, "text-anchor": "middle"}),
    text(`${d.total} review${d.total === 1 ? "" : "s"}`, {x: x(i), y: H - 7, "text-anchor": "middle", "font-size": 11})]);
  const series = lines.flatMap(([, color], k) => [
    svg("polyline", {points: data.map((d, i) => `${x(i)},${y(d.values[k])}`).join(" "), fill: "none",
      stroke: `var(--${color})`, "stroke-width": 3, "stroke-linejoin": "round"}),
    ...data.map((d, i) => svg("circle", {cx: x(i), cy: y(d.values[k]), r: 5, fill: `var(--${color})`, stroke: "#fff", "stroke-width": 2}))]);

  // Hovering a period shows its exact numbers
  const readout = el("p", {className: "readout"});
  const show = i => readout.textContent = `${byMonth ? "" : "Week of "}${data[i].label}: ` +
    lines.map(([name], k) => `${name} ${pct(data[i].values[k])}`).join(" · ");
  const marker = svg("line", {y1: top, y2: H - bottom, stroke: "var(--muted)", "stroke-dasharray": "4 4", visibility: "hidden"});
  const areas = data.map((d, i) => {
    const area = svg("rect", {x: left + step * i, y: top, width: step, height: H - top - bottom, fill: "transparent"});
    area.onmouseenter = () => { marker.setAttribute("x1", x(i)); marker.setAttribute("x2", x(i)); marker.setAttribute("visibility", "visible"); show(i); };
    return area;
  });
  show(data.length - 1);

  $("#trend").replaceChildren(
    el("div", {className: "legend"}, ...lines.map(([name, color]) => el("span", {}, el("b", {style: `background:var(--${color})`}), name))),
    svg("svg", {viewBox: `0 0 ${W} ${H}`, class: "linechart", role: "img", "aria-label": "Share of negative, mixed and positive reviews over time"},
      ...axes, ...labels, marker, ...series, ...areas),
    readout,
    el("p", {className: "note", textContent: "Share of the reviews in each period. With only a few reviews, a percentage can swing a lot."}));
}

function grid(read) {
  const all = topicCounts(read);
  if (!all.length) { $("#grid").textContent = "No known topic was mentioned."; return; }
  const found = (name, emotion) => read.filter(r => r.topics.some(t => t.topic === name && t.emotion === emotion)).length;
  const most = Math.max(...all.flatMap(c => EMOTIONS.map(e => found(c.name, e))), 1);
  $("#grid").replaceChildren(el("table", {},
    el("tr", {}, el("th"), ...EMOTIONS.map(e => el("th", {textContent: e}))),
    ...all.map(c => el("tr", {}, el("th", {textContent: c.name}), ...EMOTIONS.map(e => {
      const n = found(c.name, e);
      return el("td", {textContent: n || "", style: `background:color-mix(in srgb,var(--${e}) ${Math.round(n / most * 60)}%,var(--bg))`});
    })))));
}

// ---------- One sentence ----------
$("#go").onclick = async () => {
  $("#go").disabled = true;
  try {
    const r = await api("analyze", {text: $("#one").value, model: $("#modelChoice").value});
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
    el("h3", {textContent: name}),
    el("p", {textContent: m ? `${m.positive} and ${m.negative}` : r.confidence === null ? "" : `${pct(r.confidence)} confidence`}));
  const card = (title, ...nodes) => el("div", {className: "card"}, el("h2", {textContent: title}), ...nodes);
  if (r.parts.length) $("#detail").append(card("Part by part", el("div", {className: "list"}, ...r.parts.filter(p => !p.error).map(p =>
    el("div", {className: "row", style: `--c:var(--${p.emotion})`},
      el("span", {className: "tag", textContent: p.emotion}), el("span", {textContent: p.text}),
      el("span", {className: "score", textContent: p.confidence === null ? "" : pct(p.confidence)}))))));
  if (r.words) $("#detail").append(card(`Words behind “${m ? `${m.positive}” and “${m.negative}` : r.emotion}” (estimate)`, el("p", {}, ...r.words.flatMap(([word, s, emotion]) =>
    [el("span", {className: "word", textContent: word,
      style: s > .15 ? `background:color-mix(in srgb,var(--${emotion}) ${Math.round(Math.min(s, 1) * 55)}%,transparent)` : ""}), " "]))));
  if (r.scores) $("#detail").append(card(m ? "All emotions (average of the parts)" : "All emotions",
    ...Object.entries(r.scores).sort((a, b) => b[1] - a[1]).map(([n, v]) => el("div", {className: "bar", style: `--c:var(--${n})`},
      el("span", {textContent: n}), el("div", {}, el("i", {style: `width:${v * 100}%`})), el("span", {textContent: pct(v)})))));
}

// ---------- Model ----------
function evidence() {
  const e = info.evidence;
  if (!e) return [];
  const card = (title, ...nodes) => el("div", {className: "card", style: "margin-top:20px"}, el("h2", {textContent: title}), ...nodes);
  const note = textContent => el("p", {className: "note", textContent});
  const bar = (label, value, color, shown = pct(value)) => el("div", {className: "bar wide", style: `--c:${color}`},
    el("span", {textContent: label}), el("div", {}, el("i", {style: `width:${value * 100}%`})), el("span", {textContent: shown}));
  return [
    card("Far better than guessing",
      bar("Random guess", e.guess_random, "var(--Mixed)"),
      bar("Always the most common emotion", e.guess_most_common, "var(--Mixed)"),
      bar("DistilBERT", e.accuracy, "#2e9e6b"),
      note(`Accuracy on ${e.test_texts} test texts the model never trained on. 95% margin: ${(e.interval[0] * 100).toFixed(1)}% to ${(e.interval[1] * 100).toFixed(1)}%.`)),
    card("Every model we tried (macro F1, validation)",
      ...e.ladder.map(m => bar(m.model, m.f1, m.model === "DistilBERT" ? "#2e9e6b" : "var(--Fear)", (m.f1 * 100).toFixed(1) + "%")),
      note("DistilBERT was also trained on extra Reddit comments and negation sentences, so not all of its gain comes from the model.")),
    card("Can its confidence be trusted?",
      ...e.confidence_bands.map(b => bar(`Says ${b.band} (${b.texts} texts)`, b.accuracy, "#2e9e6b", (b.accuracy * 100).toFixed(1) + "% right")),
      note("Test set. When the model is less sure it is wrong more often, so low-confidence answers are the ones to check by hand."))
  ];
}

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
    ...evidence(),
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
  $("#modelChoice").replaceChildren(...data.models.map(name => el("option", {value: name, textContent: LABELS[name] || name})));
  $("#modelChoice").disabled = data.models.length < 2;
  model();
}).catch(error => $("#status").textContent = error.message);

// A new model means new answers: run again whatever is on screen
$("#modelChoice").onchange = () => {
  if (!$("#report").hidden) $("#run").click();
  if ($("#verdict h3")) $("#go").click();
};
