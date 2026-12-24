"use strict";
const TOPICS = {licitacao: "Licitação", nomeacao: "Nomeação", saude: "Saúde", educacao: "Educação", obras: "Obras"};
const PAGE = 20;
const $ = (id) => document.getElementById(id);
const fold = (s) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const tokens = (s) => fold(s).match(/[a-z0-9]{2,}/g) || [];
const esc = (s) => s.replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmtDate = (d) => d.split("-").reverse().join("/");

let docs = [], idf = new Map(), active = new Set(), shown = PAGE, matches = [];

function buildIndex(list) {
  const df = new Map();
  for (const d of list) {
    const tf = new Map();
    for (const t of tokens(`${d.city} ${d.excerpts.join(" ")} ${d.summary ? d.summary.text : ""}`)) tf.set(t, (tf.get(t) || 0) + 1);
    d.tf = tf;
    for (const t of tf.keys()) df.set(t, (df.get(t) || 0) + 1);
  }
  for (const [t, n] of df) idf.set(t, Math.log(1 + list.length / n));
  return list;
}

// TF-IDF; cada termo da busca casa por prefixo ("licit" acha "licitação"). Todos os termos são obrigatórios.
function score(d, terms) {
  let total = 0;
  for (const q of terms) {
    let best = 0;
    for (const [t, n] of d.tf) {
      if (t.startsWith(q)) best = Math.max(best, (1 + Math.log(n)) * idf.get(t) * (t === q ? 1.5 : 1));
    }
    if (!best) return 0;
    total += best;
  }
  return total;
}

function highlight(text, terms) {
  const ft = fold(text);
  const spans = [];
  for (const q of terms) {
    let i = 0;
    while ((i = ft.indexOf(q, i)) !== -1) { spans.push([i, i + q.length]); i += q.length; }
  }
  spans.sort((a, b) => a[0] - b[0]);
  let out = "", pos = 0;
  for (const [s, e] of spans) {
    if (s < pos) continue;
    out += esc(text.slice(pos, s)) + "<mark>" + esc(text.slice(s, e)) + "</mark>";
    pos = e;
  }
  return out + esc(text.slice(pos));
}

function pickExcerpt(d, terms) {
  const hit = d.excerpts.find((e) => terms.some((q) => fold(e).includes(q)));
  const e = hit || d.excerpts[0] || "";
  return e.length > 360 ? e.slice(0, 360) + "…" : e;
}

function run() {
  const terms = tokens($("q").value);
  const city = $("city").value, from = $("from").value, to = $("to").value;
  let list = docs.filter((d) => (!city || d.territory_id === city) && (!from || d.date >= from) &&
    (!to || d.date <= to) && [...active].every((t) => d.tags.includes(t)));
  if (terms.length) {
    list = list.map((d) => [d, score(d, terms)]).filter((x) => x[1] > 0)
      .sort((a, b) => b[1] - a[1] || (a[0].date < b[0].date ? 1 : -1)).map((x) => x[0]);
  }
  matches = list; shown = PAGE;
  render(terms);
}

function render(terms) {
  $("count").textContent = `${matches.length} diário(s) encontrado(s)`;
  $("results").innerHTML = matches.slice(0, shown).map((d) => {
    const s = d.summary;
    const sum = s ? `<p class="summary"><small>${s.kind === "ai" ? "Resumo automático por IA (pode conter erros)" : "Resumo automático (frases extraídas do texto)"}</small>${esc(s.text)}</p>` : "";
    const tags = d.tags.map((t) => `<span class="tag">${TOPICS[t]}</span>`).join("");
    return `<li class="card"><div class="meta"><b>${esc(d.city)}</b><span>${fmtDate(d.date)}</span>` +
      `${d.edition ? `<span>ed. ${esc(d.edition)}${d.extra ? " (extra)" : ""}</span>` : ""}${tags}</div>${sum}` +
      `<p class="excerpt">${highlight(pickExcerpt(d, terms), terms)}</p>` +
      `<a class="orig" href="${esc(d.url)}" target="_blank" rel="noopener">Abrir o diário original (PDF) ↗</a></li>`;
  }).join("");
  $("more").hidden = shown >= matches.length;
}

function chips() {
  $("chips").innerHTML = Object.entries(TOPICS).map(([k, v]) => `<button type="button" class="chip" data-t="${k}" aria-pressed="false">${v}</button>`).join("");
  $("chips").addEventListener("click", (e) => {
    const b = e.target.closest(".chip"); if (!b) return;
    const on = b.getAttribute("aria-pressed") !== "true";
    b.setAttribute("aria-pressed", on);
    on ? active.add(b.dataset.t) : active.delete(b.dataset.t);
    run();
  });
}

async function main() {
  chips();
  $("feeds").innerHTML = `<li><a href="rss/todos.xml">Todos</a></li>` +
    Object.entries(TOPICS).map(([k, v]) => `<li><a href="rss/${k}.xml">${v}</a></li>`).join("");
  let idx, cov = {cities: []};
  try {
    idx = await (await fetch("data/index.json")).json();
    cov = await (await fetch("data/coverage.json")).json();
  } catch (e) {
    $("status").textContent = "Não foi possível carregar os dados.";
    return;
  }
  docs = buildIndex(idx.gazettes);
  const dates = docs.map((d) => d.date).sort();
  const upd = new Date(idx.updated_at).toLocaleString("pt-BR", {timeZone: "America/Porto_Velho"});
  $("status").textContent = docs.length
    ? `Atualizado em ${upd} · ${docs.length} diários indexados · mais recente: ${fmtDate(dates[dates.length - 1])}`
    : `Atualizado em ${upd} · nenhum diário disponível`;
  const cities = [...new Map(docs.map((d) => [d.territory_id, d.city])).entries()];
  $("city").innerHTML += cities.map(([id, n]) => `<option value="${esc(id)}">${esc(n)}</option>`).join("");
  const withData = cov.cities.filter((c) => c.total);
  $("coverage-note").textContent = cov.cities.length
    ? `Dos ${cov.cities.length} municípios de RO listados pela API, ${withData.length} têm diários disponíveis` +
      `${withData.length ? ": " + withData.map((c) => `${c.city} (${c.total} diários, último em ${fmtDate(c.latest)})`).join("; ") : ""}. ` +
      `Verificado em ${new Date(cov.checked_at).toLocaleDateString("pt-BR")}.`
    : "Cobertura ainda não verificada.";
  $("coverage").innerHTML = "<tr><th>Município</th><th>Diários</th><th>Último</th></tr>" +
    cov.cities.map((c) => `<tr><td>${esc(c.city)}</td><td>${c.total ?? "erro"}</td><td>${c.latest ? fmtDate(c.latest) : "-"}</td></tr>`).join("");
  for (const id of ["q", "city", "from", "to"]) $(id).addEventListener("input", run);
  $("filters").addEventListener("submit", (e) => e.preventDefault());
  $("more").addEventListener("click", () => { shown += PAGE; render(tokens($("q").value)); });
  run();
}
main();
