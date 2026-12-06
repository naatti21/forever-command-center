"use strict";

const roster = document.getElementById("roster");
const statusLine = document.getElementById("status");
const formatNumber = new Intl.NumberFormat("en-US");
const formatDate = new Intl.DateTimeFormat("en-US", {dateStyle: "short", timeStyle: "short"});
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
  return finite(seconds) && Number.isFinite(date.valueOf()) ? formatDate.format(date) : "Unknown";
}

function card(character) {
  const item = node("li", undefined, "card");
  item.append(node("h2", character.name));
  item.append(node("p", [`Level ${formatNumber.format(character.level)}`, character.className].filter(Boolean).join(" · "), "meta"));

  const stats = node("dl", undefined, "stats");
  const xp = finite(character.xp) ? formatNumber.format(character.xp) : "Unknown";
  const xpMax = finite(character.xpMax) && character.xpMax > 0 ? formatNumber.format(character.xpMax) : null;
  stats.append(node("dt", "XP"), node("dd", xpMax ? `${xp} / ${xpMax}` : xp));
  const rested = character.restedXP ?? character.lastKnownRestedXP;
  const oldRested = character.restedXP == null && finite(rested);
  stats.append(node("dt", "Last measured rested XP"), node("dd",
    finite(rested) ? formatNumber.format(rested) + (oldRested ? " · earlier observation" : "") : "Unknown", "xp"));
  const resting = character.isResting === true ? "In rest area at observation"
    : character.isResting === false ? "Outside rest area at observation" : "Unknown";
  stats.append(node("dt", "Rest area"), node("dd", resting, "meta"));
  item.append(stats);

  item.append(node("h3", "Professions"));
  // Older addon versions can report [] while login data is still loading.
  const current = Array.isArray(character.professions) && character.professions.length ? character.professions : null;
  const previous = Array.isArray(character.lastKnownProfessions) && character.lastKnownProfessions.length ? character.lastKnownProfessions : null;
  if (!current && previous) item.append(node("p", `Last known: ${timeText(character.lastKnownProfessionsAt)}`, "stale"));
  if (current || previous) {
    const list = node("ul", undefined, "professions");
    for (const profession of current || previous) {
      list.append(node("li", `${profession.name} · ${formatNumber.format(profession.rank)} / ${formatNumber.format(profession.maxRank)}`));
    }
    item.append(list);
  } else {
    item.append(node("p", "Profession skills unavailable.", "meta"));
  }
  item.append(node("p", `Last observed: ${timeText(character.capturedAt)}`, "meta snapshot"));
  return item;
}

function render(characters) {
  const signature = JSON.stringify(characters);
  if (signature === lastSignature) return;
  lastSignature = signature;
  const sorted = [...characters].sort((a, b) => (b.capturedAt ?? 0) - (a.capturedAt ?? 0) || a.name.localeCompare(b.name, "en"));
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
      status("No saved game data yet. Log in and out in Forever.");
      return;
    }
    const characters = payload.snapshot.characters;
    if (!Array.isArray(characters)) throw new Error("Invalid snapshot");
    render(characters);
    lastCharacters = characters;
    if (payload.status === "stale") {
      status("Could not read the latest file. Showing the last valid data.", true);
    } else {
      status(characters.length ? `Characters: ${formatNumber.format(characters.length)}` : "No characters yet. Log in and out in Forever.");
    }
  } catch {
    status(lastCharacters?.length ? "Local connection lost. Showing the last observed data." :
      "Local Bridge unavailable. Check that FCC is running.", true);
  } finally {
    window.setTimeout(refresh, 3000);
  }
}

refresh();
