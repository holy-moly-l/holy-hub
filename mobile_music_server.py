from __future__ import annotations

import json
import ipaddress
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse


MOBILE_MUSIC_PORT_START = 8765
MOBILE_MUSIC_PORT_END = 8795


MOBILE_APP_HTML = r"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#111111">
  <title>Holy Hub Music</title>
  <style>
    :root {
      --bg: #111111;
      --panel: #1b1b1d;
      --card: #29292c;
      --line: #3d3d40;
      --text: #f2f0ed;
      --muted: #aaa6a0;
      --dim: #77716b;
      --accent: #d96459;
      --accent-hot: #ed7b70;
      --gold: #c9b18a;
      --input: #151518;
      color-scheme: dark;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; min-height: 100%; background: var(--bg); color: var(--text); font-family: "Segoe UI", system-ui, sans-serif; }
    body { padding: calc(42px + env(safe-area-inset-top, 0px)) 18px calc(18px + env(safe-area-inset-bottom, 0px)); }
    .app { max-width: 620px; margin: 0 auto; }
    .top { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
    .kicker { color: var(--gold); font-weight: 800; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; }
    h1 { margin: 4px 0 0; font-size: 30px; line-height: 1; }
    .pill { border: 1px solid var(--line); background: var(--panel); color: var(--muted); padding: 9px 10px; border-radius: 8px; font-weight: 800; font-size: 12px; white-space: nowrap; }
    .panel { border: 1px solid var(--line); background: var(--panel); border-radius: 8px; padding: 14px; margin-bottom: 14px; }
    .hidden { display: none !important; }
    label { display: block; color: var(--muted); font-size: 13px; font-weight: 800; margin-bottom: 8px; }
    input { width: 100%; border: 1px solid var(--line); background: var(--input); color: var(--text); border-radius: 8px; padding: 14px; font-size: 22px; font-weight: 800; letter-spacing: .18em; text-align: center; outline: none; }
    input[type="range"] { appearance: none; height: 34px; padding: 0; border: 0; background: transparent; letter-spacing: 0; }
    input[type="range"]::-webkit-slider-runnable-track { height: 7px; background: var(--input); border-radius: 999px; border: 1px solid var(--line); }
    input[type="range"]::-webkit-slider-thumb { appearance: none; width: 22px; height: 22px; margin-top: -8px; border-radius: 50%; background: var(--gold); border: 2px solid var(--text); }
    input[type="range"]::-moz-range-track { height: 7px; background: var(--input); border-radius: 999px; border: 1px solid var(--line); }
    input[type="range"]::-moz-range-thumb { width: 20px; height: 20px; border-radius: 50%; background: var(--gold); border: 2px solid var(--text); }
    select { width: 100%; border: 1px solid var(--line); background: var(--input); color: var(--text); border-radius: 8px; padding: 12px; font-size: 14px; font-weight: 800; outline: none; }
    button { border: 0; border-radius: 8px; background: var(--accent); color: var(--text); padding: 13px 14px; font-size: 15px; font-weight: 800; cursor: pointer; }
    button.secondary { background: var(--card); color: var(--text); border: 1px solid var(--line); }
    button:active { transform: translateY(1px); background: var(--accent-hot); }
    .row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; }
    .control-grid { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 10px; margin-top: 12px; }
    .control-grid label { margin: 0; white-space: nowrap; }
    .value { color: var(--gold); font-size: 12px; font-weight: 900; min-width: 42px; text-align: right; }
    .status-title { font-size: 18px; font-weight: 900; margin: 0 0 6px; line-height: 1.15; overflow-wrap: anywhere; }
    .status-line { color: var(--muted); font-size: 13px; font-weight: 700; }
    .bar { height: 7px; background: var(--input); border-radius: 999px; overflow: hidden; margin-top: 12px; }
    .bar > div { height: 100%; width: 0%; background: var(--gold); border-radius: 999px; transition: width .2s linear; }
    canvas { display: block; width: 100%; height: 220px; border-radius: 8px; background: var(--input); touch-action: none; }
    .library-title { display: flex; align-items: center; justify-content: space-between; gap: 10px; color: var(--muted); font-weight: 900; margin: 0 0 10px; }
    .track { display: grid; grid-template-columns: auto 1fr; gap: 12px; width: 100%; text-align: left; background: var(--card); border: 1px solid var(--line); color: var(--text); margin-bottom: 8px; padding: 12px; }
    .track.active { border-color: var(--accent); background: #312b2a; }
    .num { color: var(--gold); font-weight: 900; min-width: 28px; }
    .name { font-weight: 800; overflow-wrap: anywhere; }
    .small { color: var(--dim); font-size: 12px; line-height: 1.4; }
    .error { color: var(--accent-hot); font-weight: 800; margin-top: 10px; min-height: 18px; }
  </style>
</head>
<body>
  <main class="app">
    <div class="top">
      <div>
        <div class="kicker">Holy Hub Remote</div>
        <h1>Музыка</h1>
      </div>
      <div id="conn" class="pill">код</div>
    </div>

    <section id="pair" class="panel">
      <label for="code">Код с ПК</label>
      <input id="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="000000">
      <button id="pairBtn" style="width:100%; margin-top:10px;">Подключиться</button>
      <div class="small" style="margin-top:10px;">Откройте адрес из хаба через Cloudflare, Tailscale или одну локальную сеть.</div>
      <div id="pairError" class="error"></div>
    </section>

    <section id="remote" class="hidden">
      <section class="panel">
        <p id="trackTitle" class="status-title">Выберите трек</p>
        <div id="trackMeta" class="status-line">0:00 / 0:00</div>
        <div class="bar"><div id="progress"></div></div>
        <div class="control-grid">
          <label for="timeline">Таймлайн</label>
          <input id="timeline" type="range" min="0" max="1" value="0">
          <span id="timelineValue" class="value">0:00</span>
        </div>
      </section>

      <section class="panel">
        <canvas id="viz"></canvas>
      </section>

      <section class="panel">
        <div class="row">
          <button class="secondary" id="prevBtn">Назад</button>
          <button id="playBtn">Play</button>
          <button class="secondary" id="nextBtn">Дальше</button>
        </div>
        <div class="control-grid">
          <label for="volume">Громкость</label>
          <input id="volume" type="range" min="0" max="100" value="75">
          <span id="volumeValue" class="value">75%</span>
        </div>
        <div style="margin-top:12px;">
          <label for="outputDevice">Устройство вывода</label>
          <select id="outputDevice"></select>
        </div>
      </section>

      <section class="panel">
        <div class="library-title">
          <span>Библиотека</span>
          <button class="secondary" id="refreshBtn" style="padding:9px 10px; font-size:12px;">Обновить</button>
        </div>
        <div id="library"></div>
      </section>
    </section>
  </main>

  <script>
    const api = (path) => path;
    const FRAME_MS = 16;
    const STATUS_MS = 80;
    let token = localStorage.getItem("holyMusicToken") || "";
    let statusTimer = null;
    let tracks = [];
    let status = {visualizer:{levels:[]}, current_level:0};
    let touch = null;
    let ripples = [];
    let remoteRipples = [];
    let isSeeking = false;
    let isChangingVolume = false;
    let lastVizSend = 0;

    const el = (id) => document.getElementById(id);
    const codeInput = el("code");
    const canvas = el("viz");
    const ctx = canvas.getContext("2d");
    const timeline = el("timeline");
    const volume = el("volume");
    const outputDevice = el("outputDevice");

    function resizeCanvas() {
      const rect = canvas.getBoundingClientRect();
      const scale = window.devicePixelRatio || 1;
      canvas.width = Math.max(1, Math.floor(rect.width * scale));
      canvas.height = Math.max(1, Math.floor(rect.height * scale));
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
    }

    async function request(path, options={}) {
      const response = await fetch(api(path), {
        ...options,
        headers: {"Content-Type": "application/json", ...(options.headers || {})},
      });
      const data = await response.json();
      if (!response.ok || data.ok === false) throw new Error(data.error || "Ошибка");
      return data;
    }

    async function pair() {
      el("pairError").textContent = "";
      try {
        const data = await request("/api/pair", {
          method: "POST",
          body: JSON.stringify({code: codeInput.value.trim()}),
        });
        token = data.token;
        localStorage.setItem("holyMusicToken", token);
        showRemote();
      } catch (err) {
        el("pairError").textContent = err.message;
      }
    }

    function showRemote() {
      el("pair").classList.add("hidden");
      el("remote").classList.remove("hidden");
      el("conn").textContent = "онлайн";
      resizeCanvas();
      loadLibrary();
      if (statusTimer) clearTimeout(statusTimer);
      pollStatusFast();
    }

    async function loadLibrary() {
      try {
        const data = await request(`/api/library?token=${encodeURIComponent(token)}`);
        tracks = data.tracks || [];
        renderLibrary();
      } catch (err) {
        localStorage.removeItem("holyMusicToken");
        el("pair").classList.remove("hidden");
        el("remote").classList.add("hidden");
        el("conn").textContent = "код";
      }
    }

    function renderLibrary() {
      const list = el("library");
      list.innerHTML = "";
      if (!tracks.length) {
        list.innerHTML = '<div class="small">Библиотека пуста. Скачайте музыку или обновите папку на ПК.</div>';
        return;
      }
      tracks.forEach((track, index) => {
        const button = document.createElement("button");
        button.className = "track" + (status.current_index === index ? " active" : "");
        button.innerHTML = `<span class="num">${index + 1}</span><span class="name"></span>`;
        button.querySelector(".name").textContent = track.title;
        button.onclick = () => playTrack(index);
        list.appendChild(button);
      });
    }

    async function playTrack(index) {
      await request("/api/play", {method: "POST", body: JSON.stringify({token, index})});
      pollStatus();
    }

    async function control(action) {
      await request("/api/control", {method: "POST", body: JSON.stringify({token, action})});
      pollStatus();
    }

    async function setVolume(value) {
      await request("/api/volume", {method: "POST", body: JSON.stringify({token, volume: Number(value)})});
    }

    async function seekTo(value) {
      await request("/api/seek", {method: "POST", body: JSON.stringify({token, position_ms: Number(value)})});
      pollStatus();
    }

    async function setOutputDevice(value) {
      await request("/api/output", {method: "POST", body: JSON.stringify({token, device: value})});
      pollStatus();
    }

    async function sendVisualizer(action, pos) {
      if (!token || !pos) return;
      const now = performance.now();
      if (action === "pulse" && now - lastVizSend < 90) return;
      lastVizSend = now;
      const rect = canvas.getBoundingClientRect();
      const x = Math.max(0, Math.min(1, pos.x / Math.max(1, rect.width)));
      const y = Math.max(0, Math.min(1, pos.y / Math.max(1, rect.height)));
      try {
        await request("/api/visualizer", {
          method: "POST",
          body: JSON.stringify({token, action, x, y}),
        });
      } catch (_err) {}
    }

    function formatTime(ms) {
      const total = Math.max(0, Math.floor((Number(ms) || 0) / 1000));
      const minutes = Math.floor(total / 60);
      const seconds = String(total % 60).padStart(2, "0");
      return `${minutes}:${seconds}`;
    }

    function renderOutputDevices(devices, selected) {
      const values = devices || [];
      if (!values.length) return;
      const currentOptions = Array.from(outputDevice.options).map((option) => option.value);
      if (currentOptions.join("\n") !== values.join("\n")) {
        outputDevice.innerHTML = "";
        values.forEach((name) => {
          const option = document.createElement("option");
          option.value = name;
          option.textContent = name;
          outputDevice.appendChild(option);
        });
      }
      if (selected && outputDevice.value !== selected) outputDevice.value = selected;
    }

    async function pollStatus() {
      if (!token) return;
      try {
        status = await request(`/api/status?token=${encodeURIComponent(token)}`);
        el("trackTitle").textContent = status.title || "Выберите трек";
        el("trackMeta").textContent = `${status.position_text || "0:00"} / ${status.length_text || "0:00"} · ${status.state || "готово"}`;
        const ratio = status.length_ms ? Math.max(0, Math.min(100, status.position_ms / status.length_ms * 100)) : 0;
        el("progress").style.width = ratio + "%";
        timeline.max = Math.max(1, status.length_ms || 1);
        if (!isSeeking) {
          timeline.value = Math.max(0, status.position_ms || 0);
          el("timelineValue").textContent = status.position_text || "0:00";
        }
        if (!isChangingVolume) {
          volume.value = status.volume ?? 75;
          el("volumeValue").textContent = `${volume.value}%`;
        }
        renderOutputDevices(status.output_devices, status.output_device);
        remoteRipples = ((status.visualizer && status.visualizer.ripples) || []).map((r) => ({...r}));
        el("playBtn").textContent = status.playing ? "Пауза" : "Play";
        renderLibrary();
      } catch (err) {
        el("conn").textContent = "нет связи";
      }
    }

    async function pollStatusFast() {
      await pollStatus();
      if (token) statusTimer = window.setTimeout(pollStatusFast, STATUS_MS);
    }

    function addRipple(x, y, strength=1) {
      ripples.push({x, y, age: 0, life: 46, strength});
      ripples = ripples.slice(-18);
    }

    function pointerPos(event) {
      const rect = canvas.getBoundingClientRect();
      const point = event.touches ? event.touches[0] : event;
      return {x: point.clientX - rect.left, y: point.clientY - rect.top};
    }

    function draw() {
      const rect = canvas.getBoundingClientRect();
      const w = rect.width;
      const h = rect.height;
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#151518";
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = "#1b1b1d";
      ctx.lineWidth = 1;
      [h/2 - 24, h/2, h/2 + 24].forEach(y => {
        ctx.beginPath(); ctx.moveTo(18, y); ctx.lineTo(w - 18, y); ctx.stroke();
      });

      const levels = (status.visualizer && status.visualizer.levels) || [];
      const slices = Math.max(48, Math.min(100, Math.floor(w / 5)));
      const center = h / 2;
      const upper = [];
      const lower = [];
      const activePointer = touch;
      const pulse = Math.max(status.visualizer?.pulse || 0.04, ripples.length * 0.02, remoteRipples.length * 0.02, activePointer ? 0.16 : 0);

      for (let i = 0; i < slices; i++) {
        const x = 18 + i * ((w - 36) / Math.max(1, slices - 1));
        const level = levels.length ? levels[Math.floor(i / slices * levels.length)] || 0 : 0.03 + Math.sin(Date.now() / 220 + i) * 0.015;
        let interaction = 0;
        if (activePointer) {
          const d = Math.abs(x - activePointer.x);
          interaction += Math.max(0, 1 - d / Math.max(90, w * 0.24)) * 0.52;
        }
        ripples.concat(remoteRipples.map((r) => ({x: r.x * w, y: r.y * h, age: r.age, life: r.life, strength: r.strength}))).forEach(r => {
          const radius = r.age * 7.2;
          const ring = Math.max(0, 1 - Math.abs(Math.abs(x - r.x) - radius) / 34);
          interaction += ring * r.strength * Math.max(0, 1 - r.age / r.life) * 0.5;
        });
        const wave = Math.sin(i * 0.42 + Date.now() / 260) * 4;
        const boost = 10 + level * h * 0.42 + interaction * h * 0.28;
        let uy = center - boost - wave;
        let ly = center + boost * 0.72 + wave;
        if (activePointer) {
          const pull = Math.max(0, 1 - Math.abs(x - activePointer.x) / Math.max(90, w * 0.22));
          uy += (activePointer.y - uy) * pull * 0.58;
          ly += (activePointer.y - ly) * pull * 0.32;
        }
        upper.push([x, uy]);
        lower.unshift([x, ly]);
      }

      ctx.fillStyle = "#d96459";
      ctx.globalAlpha = 0.84;
      ctx.beginPath();
      upper.concat(lower).forEach(([x, y], idx) => idx ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
      ctx.closePath(); ctx.fill();
      ctx.globalAlpha = 1;

      ctx.strokeStyle = "#ead8b7";
      ctx.lineWidth = 3;
      ctx.beginPath();
      upper.forEach(([x, y], idx) => idx ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
      ctx.stroke();

      ripples.forEach(r => {
        r.age += 1;
        const fade = Math.max(0, 1 - r.age / r.life);
        ctx.strokeStyle = fade > .45 ? "#ead8b7" : "#c9b18a";
        ctx.globalAlpha = fade;
        ctx.lineWidth = 1 + r.strength * 3 * fade;
        ctx.beginPath(); ctx.arc(r.x, r.y, 8 + r.age * 7.2, 0, Math.PI * 2); ctx.stroke();
      });
      ripples = ripples.filter(r => r.age < r.life);
      remoteRipples.forEach(r => {
        r.age += 1;
        const fade = Math.max(0, 1 - r.age / r.life);
        ctx.strokeStyle = fade > .45 ? "#ead8b7" : "#c9b18a";
        ctx.globalAlpha = fade * 0.82;
        ctx.lineWidth = 1 + r.strength * 3 * fade;
        ctx.beginPath(); ctx.arc(r.x * w, r.y * h, 8 + r.age * 7.2, 0, Math.PI * 2); ctx.stroke();
      });
      remoteRipples = remoteRipples.filter(r => r.age < r.life);
      ctx.globalAlpha = 1;

      if (activePointer) {
        ctx.strokeStyle = "#ead8b7";
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(activePointer.x, activePointer.y, 34 + pulse * 70, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = "#f2f0ed";
        ctx.beginPath(); ctx.arc(activePointer.x, activePointer.y, 5, 0, Math.PI * 2); ctx.fill();
      }

      setTimeout(draw, FRAME_MS);
    }

    el("pairBtn").onclick = pair;
    el("refreshBtn").onclick = loadLibrary;
    el("prevBtn").onclick = () => control("previous");
    el("playBtn").onclick = () => control("toggle");
    el("nextBtn").onclick = () => control("next");
    timeline.addEventListener("input", () => {
      isSeeking = true;
      el("timelineValue").textContent = formatTime(timeline.value);
    });
    timeline.addEventListener("change", async () => {
      await seekTo(timeline.value);
      isSeeking = false;
    });
    volume.addEventListener("input", () => {
      isChangingVolume = true;
      el("volumeValue").textContent = `${volume.value}%`;
      window.clearTimeout(volume._timer);
      volume._timer = window.setTimeout(async () => {
        await setVolume(volume.value);
        isChangingVolume = false;
      }, 90);
    });
    outputDevice.addEventListener("change", () => setOutputDevice(outputDevice.value));
    codeInput.onkeydown = (event) => { if (event.key === "Enter") pair(); };
    function startPointer(event) {
      event.preventDefault();
      touch = pointerPos(event);
      addRipple(touch.x, touch.y, 1.1);
      sendVisualizer("pulse", touch);
      if (canvas.setPointerCapture) canvas.setPointerCapture(event.pointerId);
    }
    function movePointer(event) {
      if (!touch) return;
      event.preventDefault();
      touch = pointerPos(event);
      if (Math.random() > .62) addRipple(touch.x, touch.y, .35);
      sendVisualizer("pulse", touch);
    }
    function endPointer(event) {
      const pos = touch || pointerPos(event);
      addRipple(pos.x, pos.y, .8);
      sendVisualizer("end", pos);
      touch = null;
      if (canvas.releasePointerCapture) {
        try { canvas.releasePointerCapture(event.pointerId); } catch (_err) {}
      }
    }
    function cancelPointer(event) {
      if (!touch) return;
      const pos = touch;
      sendVisualizer("end", pos);
      touch = null;
      if (canvas.releasePointerCapture) {
        try { canvas.releasePointerCapture(event.pointerId || 0); } catch (_err) {}
      }
    }
    canvas.addEventListener("pointerdown", startPointer);
    canvas.addEventListener("pointermove", movePointer);
    canvas.addEventListener("pointerup", endPointer);
    canvas.addEventListener("pointercancel", cancelPointer);
    canvas.addEventListener("pointerleave", cancelPointer);
    canvas.addEventListener("lostpointercapture", cancelPointer);
    document.addEventListener("visibilitychange", () => { if (document.hidden && touch) cancelPointer({pointerId: 0}); });
    canvas.addEventListener("dblclick", (event) => { const pos = pointerPos(event); addRipple(pos.x, pos.y, 1.3); sendVisualizer("burst", pos); });
    window.addEventListener("resize", resizeCanvas);
    resizeCanvas();
    draw();
    if (token) showRemote();
  </script>
</body>
</html>"""


def local_ip_address() -> str:
    candidates = local_ip_candidates()
    return candidates[0] if candidates else "127.0.0.1"


def local_ip_candidates() -> list[str]:
    candidates: list[str] = []

    def add(value: str) -> None:
        if not value or value.startswith("127.") or value.startswith("169.254."):
            return
        if value not in candidates:
            candidates.append(value)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            add(str(sock.getsockname()[0]))
    except OSError:
        pass

    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            add(str(info[4][0]))
    except OSError:
        pass

    try:
        for value in socket.gethostbyname_ex(socket.gethostname())[2]:
            add(str(value))
    except OSError:
        pass

    return sorted(candidates, key=ip_priority)


def ip_priority(value: str) -> tuple[int, str]:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return (99, value)
    if address in ipaddress.ip_network("100.64.0.0/10"):
        return (0, value)
    if value.startswith("192.168."):
        return (1, value)
    if value.startswith("10."):
        return (2, value)
    if address in ipaddress.ip_network("172.16.0.0/12"):
        return (3, value)
    if address.is_private:
        return (4, value)
    return (5, value)


class MobileMusicServer:
    def __init__(self, controller: Any) -> None:
        self.controller = controller
        self.httpd: ThreadingHTTPServer | None = None
        self.thread: threading.Thread | None = None
        self.port = 0
        self.host = local_ip_address()
        self.pair_code = self.new_pair_code()
        self.token = secrets.token_urlsafe(24)

    def new_pair_code(self) -> str:
        return f"{secrets.randbelow(900000) + 100000}"

    def rotate_pair_code(self) -> str:
        self.pair_code = self.new_pair_code()
        self.token = secrets.token_urlsafe(24)
        return self.pair_code

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}" if self.port else ""

    @property
    def urls(self) -> list[str]:
        if not self.port:
            return []
        return [f"http://{host}:{self.port}" for host in local_ip_candidates() or [self.host]]

    @property
    def url_notes(self) -> list[dict[str, str]]:
        if not self.port:
            return []
        notes: list[dict[str, str]] = []
        for host in local_ip_candidates() or [self.host]:
            notes.append(
                {
                    "url": f"http://{host}:{self.port}",
                    "label": self.describe_host(host),
                }
            )
        return notes

    def describe_host(self, host: str) -> str:
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return "неизвестный адаптер"
        if address in ipaddress.ip_network("100.64.0.0/10"):
            return "Tailscale, пробовать с телефона первым"
        if host.startswith("192.168."):
            return "обычно роутер/Wi-Fi, пробовать первым"
        if host.startswith("10."):
            return "локальная сеть или VPN"
        if address in ipaddress.ip_network("172.16.0.0/12"):
            return "часто VPN/TUN/Docker, может не открыться с телефона"
        if address.is_private:
            return "локальная сеть"
        return "VPN/виртуальная сеть или внешний адрес"

    def start(self) -> None:
        if self.httpd:
            return

        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, _format: str, *_args: Any) -> None:
                return

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                if parsed.path == "/":
                    self.send_html(MOBILE_APP_HTML)
                    return
                if parsed.path == "/api/library":
                    if not self.authorized(parsed.query):
                        self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                        return
                    self.send_json({"ok": True, "tracks": outer.controller.mobile_music_library_snapshot()})
                    return
                if parsed.path == "/api/status":
                    if not self.authorized(parsed.query):
                        self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                        return
                    snapshot = outer.controller.mobile_music_status_snapshot()
                    snapshot["ok"] = True
                    self.send_json(snapshot)
                    return
                self.send_json({"ok": False, "error": "Не найдено."}, status=404)

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                payload = self.read_payload()
                if parsed.path == "/api/pair":
                    if str(payload.get("code", "")).strip() != outer.pair_code:
                        self.send_json({"ok": False, "error": "Код не совпал."}, status=403)
                        return
                    self.send_json({"ok": True, "token": outer.token})
                    return
                token = str(payload.get("token", ""))
                if token != outer.token:
                    self.send_json({"ok": False, "error": "Неверная сессия."}, status=403)
                    return
                if parsed.path == "/api/play":
                    try:
                        index = int(payload.get("index", -1))
                    except (TypeError, ValueError):
                        index = -1
                    outer.controller.mobile_music_play_index(index)
                    self.send_json({"ok": True})
                    return
                if parsed.path == "/api/control":
                    outer.controller.mobile_music_control(str(payload.get("action", "")))
                    self.send_json({"ok": True})
                    return
                if parsed.path == "/api/volume":
                    try:
                        volume = int(payload.get("volume", 75))
                    except (TypeError, ValueError):
                        volume = 75
                    outer.controller.mobile_music_set_volume(volume)
                    self.send_json({"ok": True})
                    return
                if parsed.path == "/api/seek":
                    try:
                        position_ms = int(payload.get("position_ms", 0))
                    except (TypeError, ValueError):
                        position_ms = 0
                    outer.controller.mobile_music_seek(position_ms)
                    self.send_json({"ok": True})
                    return
                if parsed.path == "/api/output":
                    outer.controller.mobile_music_set_output_device(str(payload.get("device", "")))
                    self.send_json({"ok": True})
                    return
                if parsed.path == "/api/visualizer":
                    try:
                        x_value = float(payload.get("x", 0.5))
                        y_value = float(payload.get("y", 0.5))
                    except (TypeError, ValueError):
                        x_value = 0.5
                        y_value = 0.5
                    outer.controller.mobile_music_visualizer_interaction(
                        str(payload.get("action", "")),
                        x_value,
                        y_value,
                    )
                    self.send_json({"ok": True})
                    return
                self.send_json({"ok": False, "error": "Не найдено."}, status=404)

            def authorized(self, query: str) -> bool:
                params = parse_qs(query)
                token = params.get("token", [""])[0]
                return token == outer.token

            def read_payload(self) -> dict[str, Any]:
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    data = json.loads(raw.decode("utf-8"))
                except json.JSONDecodeError:
                    return {}
                return data if isinstance(data, dict) else {}

            def send_html(self, html_text: str) -> None:
                data = html_text.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        last_error: OSError | None = None
        for port in range(MOBILE_MUSIC_PORT_START, MOBILE_MUSIC_PORT_END + 1):
            try:
                self.httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
                self.port = port
                break
            except OSError as exc:
                last_error = exc
        if not self.httpd:
            raise OSError(f"Не смог запустить мобильный сервер: {last_error}")

        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        if not self.httpd:
            return
        self.httpd.shutdown()
        self.httpd.server_close()
        self.httpd = None
        self.port = 0
