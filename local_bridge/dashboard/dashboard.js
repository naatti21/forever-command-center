"use strict";

const roster = document.getElementById("roster");
const statusLine = document.getElementById("status");
const formatNumber = new Intl.NumberFormat("fi-FI");
const formatDate = new Intl.DateTimeFormat("fi-FI", {dateStyle: "short", timeStyle: "short"});
let lastCharacters;
let lastSignature;

function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = value;
  if (className) element.className = className;
  return element;
}

function status(message, warning = false) {
  if (statusLine.textContent !== message) statusLine.textContent = message;
  statusLine.dataset.kind = warning ? "warning" : "info";
}

function finite(value) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0;
}

function timeText(seconds) {
  const date = new Date(seconds * 1000);
  return finite(seconds) && Number.isFinite(date.valueOf()) ? formatDate.format(date) : "ei tiedossa";
}

function card(character) {
  const item = node("li", undefined, "card");
  item.append(node("h2", character.name));
  item.append(node("p", [`Taso ${formatNumber.format(character.level)}`, character.className].filter(Boolean).join(" · "), "meta"));

  const stats = node("dl", undefined, "stats");
  const xp = finite(character.xp) ? formatNumber.format(character.xp) : "Ei tiedossa";
  const xpMax = finite(character.xpMax) && character.xpMax > 0 ? formatNumber.format(character.xpMax) : null;
  stats.append(node("dt", "XP"), node("dd", xpMax ? `${xp} / ${xpMax}` : xp));
  const rested = character.restedXP ?? character.lastKnownRestedXP;
  const oldRested = character.restedXP == null && finite(rested);
  stats.append(node("dt", "Rested XP (viimeksi mitattu)"), node("dd",
    finite(rested) ? formatNumber.format(rested) + (oldRested ? " · aiempi tallenne" : "") : "Ei tiedossa", "xp"));
  const resting = character.isResting === true ? "Lepoalueella tallennushetkellä"
    : character.isResting === false ? "Lepoalueen ulkopuolella tallennushetkellä" : "Ei tiedossa";
  stats.append(node("dt", "Lepoalue"), node("dd", resting, "meta"));
  item.append(stats);

  item.append(node("h3", "Ammatit"));
  // Older addon versions can report [] while login data is still loading.
  const current = Array.isArray(character.professions) && character.professions.length ? character.professions : null;
  const previous = Array.isArray(character.lastKnownProfessions) && character.lastKnownProfessions.length ? character.lastKnownProfessions : null;
  if (!current && previous) item.append(node("p", `Viimeksi tiedossa: ${timeText(character.lastKnownProfessionsAt)}`, "stale"));
  if (current || previous) {
    const list = node("ul", undefined, "professions");
    for (const profession of current || previous) {
      list.append(node("li", `${profession.name} · ${formatNumber.format(profession.rank)} / ${formatNumber.format(profession.maxRank)}`));
    }
    item.append(list);
  } else {
    item.append(node("p", "Ammattitietoja ei vielä saatu.", "meta"));
  }
  item.append(node("p", `Viimeisin tallennus: ${timeText(character.capturedAt)}`, "meta snapshot"));
  return item;
}

function render(characters) {
  const signature = JSON.stringify(characters);
  if (signature === lastSignature) return;
  lastSignature = signature;
  const sorted = [...characters].sort((a, b) => (b.capturedAt ?? 0) - (a.capturedAt ?? 0) || a.name.localeCompare(b.name, "fi"));
  roster.replaceChildren(...sorted.map(card));
}

async function refresh() {
  try {
    const response = await fetch("/api/snapshot", {cache: "no-store", mode: "same-origin"});
    if (!response.ok && response.status !== 503) throw new Error("Bridge response unavailable");
    const payload = await response.json();
    if (!payload.snapshot) {
      render([]);
      lastCharacters = undefined;
      status("Ei tallennettuja pelitietoja vielä. Käy pelissä ja kirjaudu ulos.");
      return;
    }
    const characters = payload.snapshot.characters;
    if (!Array.isArray(characters)) throw new Error("Invalid snapshot");
    render(characters);
    lastCharacters = characters;
    if (payload.status === "stale") {
      status("Uusinta tiedostoa ei voitu lukea. Näytetään viimeksi onnistuneesti luetut tiedot.", true);
    } else {
      status(characters.length ? `Hahmoja: ${formatNumber.format(characters.length)}` : "Ei vielä hahmoja. Käy pelissä ja kirjaudu ulos.");
    }
  } catch {
    status(lastCharacters?.length ? "Paikallinen yhteys katkesi. Näytetään viimeksi luetut tiedot." :
      "Paikallista yhteyttä ei saatu. Tarkista, että FCC:n paikallinen silta on käynnissä.", true);
  } finally {
    window.setTimeout(refresh, 3000);
  }
}

refresh();
