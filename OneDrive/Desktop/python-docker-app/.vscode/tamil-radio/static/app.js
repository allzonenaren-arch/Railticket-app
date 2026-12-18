const $ = (s) => document.querySelector(s);
const audio = $("#audio");
const state = { stations: [], queue: [], index: -1, current: null };
const FAV_KEY = "tamil-radio-favs";

function loadFavs() { try { return JSON.parse(localStorage.getItem(FAV_KEY)) || {}; } catch { return {}; } }
function saveFavs(f) { try { localStorage.setItem(FAV_KEY, JSON.stringify(f)); } catch {} }
let favs = loadFavs();

async function getJSON(url) {
  const r = await fetch(url);
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "Something went wrong");
  return data;
}

function row(item, kind, list) {
  const li = document.createElement("li");
  li.className = "row";
  li.dataset.id = item.id;
  const art = kind === "station" ? item.favicon : item.art;
  const img = art
    ? Object.assign(document.createElement("img"), { src: art, alt: "", loading: "lazy" })
    : Object.assign(document.createElement("div"), { className: "ph", textContent: kind === "station" ? "📻" : "♪" });
  if (art) img.onerror = () => img.replaceWith(Object.assign(document.createElement("div"), { className: "ph", textContent: kind === "station" ? "📻" : "♪" }));
  const text = document.createElement("div");
  text.style.minWidth = 0;
  const title = kind === "station" ? item.name : item.title;
  const sub = kind === "station"
    ? [item.city, item.bitrate ? item.bitrate + " kbps" : "", (item.tags || "").split(",").slice(0, 3).join(", ")].filter(Boolean).join(" • ")
    : [item.artist, item.album].filter(Boolean).join(" • ");
  text.innerHTML = `<div class="t"></div><div class="s"></div>`;
  text.querySelector(".t").textContent = title;
  text.querySelector(".s").textContent = sub;
  const fav = document.createElement("button");
  fav.className = "fav";
  fav.textContent = "★";
  fav.setAttribute("aria-label", "Favourite " + title);
  fav.setAttribute("aria-pressed", !!favs[kind + item.id]);
  fav.onclick = () => {
    if (favs[kind + item.id]) delete favs[kind + item.id]; else favs[kind + item.id] = { kind, item };
    saveFavs(favs);
    fav.setAttribute("aria-pressed", !!favs[kind + item.id]);
    renderFavs();
  };
  const play = document.createElement("button");
  play.className = "play";
  play.textContent = "Play";
  play.setAttribute("aria-label", "Play " + title);
  play.onclick = () => start(item, kind, list);
  li.append(img, text, fav, play);
  return li;
}

function start(item, kind, list) {
  state.queue = kind === "song" ? list : [];
  state.index = kind === "song" ? list.findIndex((x) => x.id === item.id) : -1;
  state.current = { item, kind };
  audio.src = item.url;
  audio.play().catch(() => showError("Could not start playback. Try another one."));
  const title = kind === "station" ? item.name : item.title;
  $("#p-title").textContent = title;
  $("#p-sub").textContent = kind === "station" ? "Live radio • connecting…" : item.artist;
  const art = $("#p-art");
  const src = kind === "station" ? item.favicon : item.art;
  if (src) { art.src = src; art.hidden = false; } else art.hidden = true;
  const isSong = kind === "song";
  $("#p-seek").disabled = !isSong;
  $("#p-prev").disabled = !isSong || state.index <= 0;
  $("#p-next").disabled = !isSong || state.index >= state.queue.length - 1;
  $("#p-toggle").disabled = false;
  markPlaying(item.id);
  moveNeedle(kind, item);
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({ title, artist: isSong ? item.artist : "Live radio", artwork: src ? [{ src }] : [] });
  }
}

function showError(msg) { $("#p-sub").textContent = msg; }
function markPlaying(id) {
  document.querySelectorAll(".row").forEach((r) => r.classList.toggle("playing", r.dataset.id == id));
}
function moveNeedle(kind, item) {
  if (kind !== "station") return;
  const i = state.stations.findIndex((s) => s.id === item.id);
  const pct = state.stations.length > 1 ? 4 + (i / (state.stations.length - 1)) * 92 : 50;
  $("#needle").style.left = pct + "%";
}

audio.addEventListener("playing", () => {
  $("#p-toggle").textContent = "⏸";
  if (state.current?.kind === "station") $("#p-sub").textContent = "Live radio • playing";
});
audio.addEventListener("pause", () => { $("#p-toggle").textContent = "▶"; });
audio.addEventListener("waiting", () => { if (state.current?.kind === "station") $("#p-sub").textContent = "Live radio • buffering…"; });
audio.addEventListener("error", () => {
  if (state.current) showError("This " + (state.current.kind === "station" ? "station" : "song") + " is not responding. Pick another one.");
});
audio.addEventListener("ended", () => { if (state.queue.length && state.index < state.queue.length - 1) step(1); });
audio.addEventListener("timeupdate", () => {
  if (state.current?.kind === "song" && audio.duration) $("#p-seek").value = (audio.currentTime / audio.duration) * 100;
});
$("#p-seek").oninput = (e) => { if (audio.duration) audio.currentTime = (e.target.value / 100) * audio.duration; };
$("#p-vol").oninput = (e) => { audio.volume = e.target.value; };
audio.volume = 0.8;
$("#p-toggle").onclick = () => (audio.paused ? audio.play() : audio.pause());
function step(d) { const n = state.queue[state.index + d]; if (n) start(n, "song", state.queue); }
$("#p-prev").onclick = () => step(-1);
$("#p-next").onclick = () => step(1);
if ("mediaSession" in navigator) {
  navigator.mediaSession.setActionHandler("previoustrack", () => step(-1));
  navigator.mediaSession.setActionHandler("nexttrack", () => step(1));
}

/* Tabs */
document.querySelectorAll(".tabs button").forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll(".tabs button").forEach((x) => x.setAttribute("aria-selected", x === b));
    ["radio", "songs", "fav"].forEach((v) => ($("#view-" + v).hidden = v !== b.dataset.view));
  };
});

/* Radio */
function renderStations() {
  const q = $("#radio-filter").value.trim().toLowerCase();
  const list = state.stations.filter((s) => (s.name + " " + s.city + " " + s.tags).toLowerCase().includes(q));
  const ul = $("#radio-list");
  ul.innerHTML = "";
  list.forEach((s) => ul.append(row(s, "station", list)));
  $("#radio-status").textContent = list.length ? list.length + " stations" : "No station matches that filter.";
  if (state.current) markPlaying(state.current.item.id);
}
async function loadStations() {
  try {
    state.stations = await getJSON("/api/stations");
    renderStations();
  } catch (e) {
    $("#radio-status").textContent = e.message;
    $("#radio-status").classList.add("error");
  }
}
$("#radio-filter").oninput = renderStations;
$("#ticks").innerHTML = "<i></i>".repeat(41);

/* Songs */
async function searchSongs(q) {
  $("#song-status").textContent = "Searching…";
  $("#song-status").classList.remove("error");
  try {
    const songs = await getJSON("/api/songs?q=" + encodeURIComponent(q));
    const ul = $("#song-list");
    ul.innerHTML = "";
    songs.forEach((s) => ul.append(row(s, "song", songs)));
    $("#song-status").textContent = songs.length ? "" : "No songs found. Try another name.";
  } catch (e) {
    $("#song-status").textContent = e.message;
    $("#song-status").classList.add("error");
  }
}
$("#song-form").onsubmit = (e) => { e.preventDefault(); searchSongs($("#song-q").value); };
async function loadLibrary() {
  try {
    const songs = await getJSON("/api/library");
    const ul = $("#library-list");
    ul.innerHTML = "";
    if (!songs.length) ul.innerHTML = '<li class="status">No files yet. Copy your .mp3 files into static/music.</li>';
    songs.forEach((s) => ul.append(row(s, "song", songs)));
  } catch {}
}

/* Favourites */
function renderFavs() {
  const ul = $("#fav-list");
  ul.innerHTML = "";
  const entries = Object.values(favs);
  entries.forEach(({ kind, item }) => ul.append(row(item, kind, entries.filter((e) => e.kind === "song").map((e) => e.item))));
  $("#fav-status").textContent = entries.length ? "" : "Tap ★ on a station or song to keep it here.";
}

loadStations();
loadLibrary();
searchSongs("tamil hits");
renderFavs();
