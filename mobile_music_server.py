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
      --bg: #0f1012;
      --panel: #18191d;
      --panel-2: #202126;
      --card: #24252b;
      --line: #34363d;
      --text: #f4f1eb;
      --muted: #b4ada4;
      --dim: #7f7972;
      --accent: #df655d;
      --accent-hot: #f07870;
      --gold: #dbc696;
      --input: #121317;
      color-scheme: dark;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; width: 100%; height: 100%; overflow: hidden; background: var(--bg); color: var(--text); font-family: "Segoe UI", system-ui, sans-serif; }
    body { padding: env(safe-area-inset-top, 0px) 10px calc(8px + env(safe-area-inset-bottom, 0px)); }
    .app { display: flex; flex-direction: column; gap: 6px; max-width: 620px; height: 100%; min-height: 0; margin: 0 auto; }
    .top { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex: 0 0 auto; }
    .top-actions { display: flex; align-items: center; gap: 8px; }
    .kicker { color: var(--gold); font-weight: 800; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; }
    h1 { margin: 1px 0 0; font-size: 22px; line-height: 1; }
    .pill { display: none; border: 1px solid var(--line); background: var(--panel); color: var(--muted); padding: 7px 9px; border-radius: 8px; font-weight: 800; font-size: 11px; white-space: nowrap; }
    .panel { border: 1px solid var(--line); background: var(--panel); border-radius: 8px; padding: 7px; margin: 0; min-height: 0; }
    .hidden { display: none !important; }
    #remote { display: grid; grid-template-rows: auto minmax(145px, 1fr) auto auto minmax(230px, 1.8fr); gap: 6px; flex: 1 1 auto; min-height: 0; }
    label { display: block; color: var(--muted); font-size: 12px; font-weight: 800; margin-bottom: 5px; }
    input { width: 100%; border: 1px solid var(--line); background: var(--input); color: var(--text); border-radius: 8px; padding: 14px; font-size: 22px; font-weight: 800; letter-spacing: .18em; text-align: center; outline: none; }
    input[type="range"] { appearance: none; height: 26px; padding: 0; border: 0; background: transparent; letter-spacing: 0; }
    input[type="range"]::-webkit-slider-runnable-track { height: 7px; background: var(--input); border-radius: 999px; border: 1px solid var(--line); }
    input[type="range"]::-webkit-slider-thumb { appearance: none; width: 22px; height: 22px; margin-top: -8px; border-radius: 50%; background: var(--gold); border: 2px solid var(--text); }
    input[type="range"]::-moz-range-track { height: 7px; background: var(--input); border-radius: 999px; border: 1px solid var(--line); }
    input[type="range"]::-moz-range-thumb { width: 20px; height: 20px; border-radius: 50%; background: var(--gold); border: 2px solid var(--text); }
    select { width: 100%; border: 1px solid var(--line); background: var(--input); color: var(--text); border-radius: 8px; padding: 8px; font-size: 13px; font-weight: 800; outline: none; }
    button { border: 0; border-radius: 8px; background: var(--accent); color: var(--text); padding: 10px 12px; font-size: 14px; font-weight: 800; cursor: pointer; }
    button.secondary { background: var(--card); color: var(--text); border: 1px solid var(--line); }
    button:active { transform: translateY(1px); background: var(--accent-hot); }
    .row { display: grid; grid-template-columns: 1fr 1.2fr 1fr; gap: 8px; }
    .control-grid { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 8px; margin-top: 2px; }
    .control-grid label { margin: 0; white-space: nowrap; }
    .value { color: var(--gold); font-size: 12px; font-weight: 900; min-width: 42px; text-align: right; }
    .status-title { font-size: 15px; font-weight: 900; margin: 0 0 4px; line-height: 1.15; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .status-line { color: var(--muted); font-size: 12px; font-weight: 700; }
    .bar { height: 5px; background: var(--input); border-radius: 999px; overflow: hidden; margin-top: 7px; }
    .bar > div { height: 100%; width: 0%; background: var(--gold); border-radius: 999px; transition: width .2s linear; }
    .viz-panel { padding: 5px; min-height: 145px; overflow: hidden; }
    canvas { display: block; width: 100%; height: 100%; min-height: 132px; border-radius: 8px; background: var(--input); touch-action: none; }
    .compact-panel { display: grid; grid-template-columns: 1fr; gap: 6px; }
    .target-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .target-btn.active { background: var(--accent); border-color: transparent; color: var(--text); }
    .output-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; align-items: end; }
    .timeline-panel { padding: 7px 8px; }
    .library-panel { display: grid; grid-template-rows: auto auto auto 1fr; min-height: 0; }
    .library-title { display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--muted); font-weight: 900; margin: 0 0 6px; }
    .library-actions { display: flex; gap: 6px; align-items: center; }
    .search-grid { display: grid; grid-template-columns: 116px 1fr auto; gap: 6px; margin-bottom: 6px; }
    .search-grid .form-input, .search-grid select { min-width: 0; }
    .search-results { display: grid; gap: 6px; max-height: 122px; overflow-y: auto; margin-bottom: 6px; }
    .search-item { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: center; padding: 8px; border-radius: 8px; background: var(--card); border: 1px solid var(--line); }
    .search-name { font-weight: 800; font-size: 13px; line-height: 1.2; }
    .search-meta { color: var(--muted); font-size: 11px; margin-top: 3px; line-height: 1.2; }
    #library { min-height: 0; overflow-y: auto; padding-right: 2px; }
    .track { display: grid; grid-template-columns: auto 1fr auto auto; gap: 10px; align-items: center; width: 100%; text-align: left; background: var(--card); border: 1px solid var(--line); color: var(--text); margin-bottom: 7px; padding: 9px; border-radius: 8px; }
    .track.active { border-color: var(--accent); background: #302b2a; }
    .track:active { transform: translateY(1px); }
    .num { color: var(--gold); font-weight: 900; min-width: 28px; }
    .name { font-weight: 800; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .duration { color: var(--gold); font-size: 12px; font-weight: 900; background: var(--panel-2); padding: 5px 7px; border-radius: 8px; }
    .fav { min-width: 34px; border: 1px solid var(--line); background: var(--panel-2); color: var(--muted); padding: 7px 8px; }
    .fav.on { color: var(--gold); border-color: var(--gold); }
    .form-grid { display: grid; gap: 8px; }
    .form-input { width: 100%; border: 1px solid var(--line); background: var(--input); color: var(--text); border-radius: 8px; padding: 12px; font-size: 15px; font-weight: 700; letter-spacing: 0; text-align: left; }
    .auth-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; }
    .user-chip { color: var(--gold); font-size: 12px; font-weight: 900; white-space: nowrap; }
    .small { color: var(--dim); font-size: 12px; line-height: 1.4; }
    .error { color: var(--accent-hot); font-weight: 800; margin-top: 10px; min-height: 18px; }
    @media (max-width: 430px) {
      body { padding-left: 10px; padding-right: 10px; }
      h1 { font-size: 20px; }
    }
  </style>
</head>
<body>
  <main class="app">
    <div class="top">
      <div>
        <div class="kicker">Holy Hub Remote</div>
        <h1>Музыка</h1>
      </div>
      <div id="userBar" class="top-actions hidden">
        <span id="userName" class="user-chip"></span>
        <button id="logoutBtn" class="secondary" style="padding:8px 10px; font-size:12px;">Выйти</button>
      </div>
      <div id="conn" class="pill"></div>
    </div>

    <section id="auth" class="panel hidden">
      <div class="small" style="margin-bottom:10px;">Создайте аккаунт или войдите, чтобы управлять пультом онлайн.</div>
      <div class="form-grid">
        <input id="authUsername" class="form-input" autocomplete="username" placeholder="Логин">
        <input id="authPassword" class="form-input" type="password" autocomplete="current-password" placeholder="Пароль">
      </div>
      <div class="auth-actions">
        <button id="loginBtn">Войти</button>
        <button id="registerBtn" class="secondary">Регистрация</button>
      </div>
      <div id="authError" class="error"></div>
    </section>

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
      </section>

      <section class="panel viz-panel">
        <canvas id="viz"></canvas>
      </section>

      <section class="panel timeline-panel">
        <div class="control-grid">
          <label for="timeline">Таймлайн</label>
          <input id="timeline" type="range" min="0" max="1" value="0">
          <span id="timelineValue" class="value">0:00</span>
        </div>
      </section>

      <section class="panel compact-panel">
        <div class="target-row">
          <button class="secondary target-btn active" id="targetMobileBtn">Мобилка</button>
          <button class="secondary target-btn" id="targetPcBtn">ПК</button>
        </div>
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
        <div class="output-row">
          <label for="outputDevice">Вывод</label>
          <select id="outputDevice"></select>
        </div>
      </section>

      <section class="panel library-panel">
        <div class="library-title">
          <span>Библиотека</span>
          <div class="library-actions">
            <button class="secondary" id="favFilterBtn" style="padding:9px 10px; font-size:12px;">Все</button>
            <button class="secondary" id="refreshBtn" style="padding:9px 10px; font-size:12px;">Обновить</button>
          </div>
        </div>
        <div class="search-grid">
          <select id="searchSource">
            <option value="archive_audio">Архив аудио</option>
            <option value="archive_live_music">Live Music</option>
            <option value="archive_netlabels">Netlabels</option>
            <option value="archive_video">Архив видео</option>
          </select>
          <input id="searchQuery" class="form-input" placeholder="Что скачать на сервер">
          <button id="searchBtn">Найти</button>
        </div>
        <div id="searchResults" class="search-results hidden"></div>
        <div id="library"></div>
      </section>
    </section>
  </main>
  <audio id="mobileAudio" preload="metadata" crossorigin="anonymous"></audio>

  <script>
    const api = (path) => path;
    const STATUS_MS = 230;
    const AUTH_REQUIRED = !!window.__holyAuthRequired;
    const AUTO_PAIR_CODE = window.__holyAutoPairCode || "";
    let token = localStorage.getItem("holyMusicToken") || "";
    let authToken = localStorage.getItem("holyHubAuthToken") || "";
    let currentUser = null;
    let statusTimer = null;
    let tracks = [];
    let status = {visualizer:{levels:[]}, current_level:0};
    let vizWidth = 1;
    let vizHeight = 1;
    let trackButtons = [];
    let lastLibraryKey = "";
    let lastActiveIndex = null;
    let touch = null;
    let ripples = [];
    let remoteRipples = [];
    let isSeeking = false;
    let isChangingVolume = false;
    let lastVizSend = 0;
    let favoriteOnly = false;
    let lastFridayReplyId = Number(localStorage.getItem("holyFridayReplyId") || "0");
    let playbackTarget = "mobile";
    let searchResults = [];
    let mobileAudioUrl = "";
    let localLevels = [];
    let audioContext = null;
    let analyser = null;
    let audioSourceNode = null;
    let localPulse = 0.04;
    let lastMobileSyncAt = 0;

    const el = (id) => document.getElementById(id);
    const codeInput = el("code");
    const authPanel = el("auth");
    const authUsername = el("authUsername");
    const authPassword = el("authPassword");
    const authError = el("authError");
    const userBar = el("userBar");
    const userName = el("userName");
    const canvas = el("viz");
    const ctx = canvas.getContext("2d");
    const timeline = el("timeline");
    const volume = el("volume");
    const outputDevice = el("outputDevice");
    const trackTitle = el("trackTitle");
    const trackMeta = el("trackMeta");
    const progress = el("progress");
    const playBtn = el("playBtn");
    const timelineValue = el("timelineValue");
    const volumeValue = el("volumeValue");
    const library = el("library");
    const conn = el("conn");
    const favFilterBtn = el("favFilterBtn");
    const logoutBtn = el("logoutBtn");
    const searchSource = el("searchSource");
    const searchQuery = el("searchQuery");
    const searchBtn = el("searchBtn");
    const searchResultsBox = el("searchResults");
    const targetMobileBtn = el("targetMobileBtn");
    const targetPcBtn = el("targetPcBtn");
    const mobileAudio = el("mobileAudio");

    function syncNativeAuth() {
      if (!window.HolyHubNative) return;
      try {
        if (authToken && typeof window.HolyHubNative.setAuthToken === "function") {
          window.HolyHubNative.setAuthToken(authToken);
        } else if (!authToken && typeof window.HolyHubNative.clearAuthToken === "function") {
          window.HolyHubNative.clearAuthToken();
        }
      } catch (_err) {}
    }

    function setAuthToken(value) {
      authToken = value || "";
      if (authToken) {
        localStorage.setItem("holyHubAuthToken", authToken);
      } else {
        localStorage.removeItem("holyHubAuthToken");
      }
      syncNativeAuth();
    }

    function showAuth(message="") {
      if (authPanel) authPanel.classList.remove("hidden");
      el("pair").classList.add("hidden");
      el("remote").classList.add("hidden");
      userBar.classList.add("hidden");
      authError.textContent = message;
    }

    function hideAuth() {
      if (authPanel) authPanel.classList.add("hidden");
      authError.textContent = "";
    }

    function updateUserBar() {
      if (!AUTH_REQUIRED || !authToken || !currentUser || !currentUser.username) {
        userBar.classList.add("hidden");
        return;
      }
      userBar.classList.remove("hidden");
      userName.textContent = currentUser.username;
    }

    function resizeCanvas() {
      const rect = canvas.getBoundingClientRect();
      vizWidth = Math.max(1, rect.width);
      vizHeight = Math.max(1, rect.height);
      const scale = Math.min(window.devicePixelRatio || 1, 1.35);
      canvas.width = Math.max(1, Math.floor(vizWidth * scale));
      canvas.height = Math.max(1, Math.floor(vizHeight * scale));
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
    }

    async function request(path, options={}) {
      const response = await fetch(api(path), {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...(authToken ? {"Authorization": `Bearer ${authToken}`} : {}),
          ...(options.headers || {}),
        },
      });
      const data = await response.json();
      if (!response.ok || data.ok === false) throw new Error(data.error || "Ошибка");
      return data;
    }

    async function requestBlob(path, options={}) {
      const response = await fetch(api(path), {
        ...options,
        headers: {
          ...(authToken ? {"Authorization": `Bearer ${authToken}`} : {}),
          ...(options.headers || {}),
        },
      });
      if (!response.ok) {
        let message = "Ошибка";
        try {
          const data = await response.json();
          message = data.error || message;
        } catch (_err) {}
        throw new Error(message);
      }
      return response.blob();
    }

    function mobileMediaUrl(index) {
      return `/api/media?token=${encodeURIComponent(token)}&index=${encodeURIComponent(index)}`;
    }

    function updateTargetButtons() {
      targetMobileBtn.classList.toggle("active", playbackTarget === "mobile");
      targetPcBtn.classList.toggle("active", playbackTarget === "pc");
      searchSource.disabled = playbackTarget !== "mobile";
      searchQuery.disabled = playbackTarget !== "mobile";
      searchBtn.disabled = playbackTarget !== "mobile";
      searchResultsBox.classList.toggle("hidden", playbackTarget !== "mobile" || !searchResults.length);
      outputDevice.disabled = playbackTarget !== "pc";
    }

    async function setPlaybackTarget(value) {
      const target = value === "pc" ? "pc" : "mobile";
      await request("/api/target", {method: "POST", body: JSON.stringify({token, target})});
      playbackTarget = target;
      if (target === "pc") {
        stopMobileAudio(false);
      }
      updateTargetButtons();
      await loadLibrary();
      pollStatus();
    }

    async function login() {
      authError.textContent = "";
      try {
        const data = await request("/api/login", {
          method: "POST",
          body: JSON.stringify({username: authUsername.value.trim(), password: authPassword.value}),
        });
        setAuthToken(data.auth_token || "");
        currentUser = data.user || null;
        updateUserBar();
        hideAuth();
        await pair();
      } catch (err) {
        authError.textContent = err.message;
      }
    }

    async function registerUser() {
      authError.textContent = "";
      try {
        const data = await request("/api/register", {
          method: "POST",
          body: JSON.stringify({username: authUsername.value.trim(), password: authPassword.value}),
        });
        setAuthToken(data.auth_token || "");
        currentUser = data.user || null;
        updateUserBar();
        hideAuth();
        await pair();
      } catch (err) {
        authError.textContent = err.message;
      }
    }

    async function loadCurrentUser() {
      if (!AUTH_REQUIRED || !authToken) return false;
      try {
        const data = await request("/api/me");
        currentUser = data.user || null;
        updateUserBar();
        return true;
      } catch (_err) {
        setAuthToken("");
        currentUser = null;
        return false;
      }
    }

    async function logout() {
      try {
        if (authToken) {
          await request("/api/logout", {method: "POST", body: JSON.stringify({})});
        }
      } catch (_err) {}
      token = "";
      currentUser = null;
      localStorage.removeItem("holyMusicToken");
      setAuthToken("");
      showAuth();
    }

    async function pair() {
      el("pairError").textContent = "";
      if (AUTH_REQUIRED && !authToken) {
        showAuth("Сначала войдите в аккаунт.");
        return;
      }
      try {
        const data = await request("/api/pair", {
          method: "POST",
          body: JSON.stringify({code: AUTO_PAIR_CODE || codeInput.value.trim()}),
        });
        token = data.token;
        localStorage.setItem("holyMusicToken", token);
        showRemote();
      } catch (err) {
        if (AUTH_REQUIRED) {
          showAuth(err.message);
        } else {
          el("pairError").textContent = err.message;
        }
      }
    }

    function showRemote() {
      hideAuth();
      el("pair").classList.add("hidden");
      el("remote").classList.remove("hidden");
      conn.textContent = "";
      updateTargetButtons();
      renderSearchResults();
      updateUserBar();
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
        token = "";
        el("pair").classList.remove("hidden");
        el("remote").classList.add("hidden");
        conn.textContent = "";
        if (AUTH_REQUIRED && authToken) {
          pair();
        } else if (AUTH_REQUIRED) {
          showAuth();
        }
      }
    }

    async function runSearch() {
      if (playbackTarget !== "mobile") return;
      const query = (searchQuery.value || "").trim();
      if (!query) {
        searchResults = [];
        renderSearchResults();
        return;
      }
      searchBtn.disabled = true;
      searchBtn.textContent = "Ищу";
      try {
        const data = await request("/api/search", {
          method: "POST",
          body: JSON.stringify({token, query, source: searchSource.value}),
        });
        searchResults = data.results || [];
        renderSearchResults();
      } catch (err) {
        searchResults = [];
        searchResultsBox.classList.remove("hidden");
        searchResultsBox.innerHTML = `<div class="small">${err.message}</div>`;
      } finally {
        searchBtn.disabled = playbackTarget !== "mobile";
        searchBtn.textContent = "Найти";
      }
    }

    function renderSearchResults() {
      if (playbackTarget !== "mobile") {
        searchResultsBox.classList.add("hidden");
        searchResultsBox.innerHTML = "";
        return;
      }
      if (!searchResults.length) {
        searchResultsBox.classList.add("hidden");
        searchResultsBox.innerHTML = "";
        return;
      }
      searchResultsBox.classList.remove("hidden");
      searchResultsBox.innerHTML = "";
      searchResults.forEach((item) => {
        const row = document.createElement("div");
        row.className = "search-item";
        const meta = document.createElement("div");
        meta.innerHTML = `<div class="search-name"></div><div class="search-meta"></div>`;
        meta.querySelector(".search-name").textContent = item.title || "Без названия";
        meta.querySelector(".search-meta").textContent = [item.creator, item.source].filter(Boolean).join(" · ");
        const button = document.createElement("button");
        button.textContent = "Скачать";
        button.onclick = () => downloadSearchResult(item.id);
        row.appendChild(meta);
        row.appendChild(button);
        searchResultsBox.appendChild(row);
      });
    }

    async function downloadSearchResult(index) {
      const button = Array.from(searchResultsBox.querySelectorAll("button")).find((item) => item.onclick);
      try {
        await request("/api/download", {method: "POST", body: JSON.stringify({token, result_index: Number(index)})});
        await loadLibrary();
      } catch (err) {
        searchResultsBox.classList.remove("hidden");
        searchResultsBox.innerHTML = `<div class="small">${err.message}</div>`;
      } finally {
        if (button) button.disabled = false;
      }
    }

    function renderLibrary() {
      const visibleTracks = favoriteOnly ? tracks.filter((track) => !!track.favorite) : tracks;
      const libraryKey = `${favoriteOnly ? "fav" : "all"}|` + tracks.map((track) => `${track.id ?? ""}:${track.title}:${track.duration_ms || 0}:${track.favorite ? 1 : 0}`).join("|");
      if (libraryKey === lastLibraryKey) {
        updateActiveTrack();
        return;
      }
      lastLibraryKey = libraryKey;
      trackButtons = [];
      library.innerHTML = "";
      favFilterBtn.textContent = favoriteOnly ? "Любимые" : "Все";
      if (!visibleTracks.length) {
        library.innerHTML = favoriteOnly
          ? '<div class="small">Любимых треков пока нет. Нажмите сердце у трека.</div>'
          : (playbackTarget === "pc"
            ? '<div class="small">ПК-библиотека пока недоступна. Проверьте, что хаб на компьютере онлайн.</div>'
            : '<div class="small">Библиотека пуста. Найдите и скачайте треки прямо на сервер.</div>');
        return;
      }
      visibleTracks.forEach((track, visibleIndex) => {
        const trackIndex = Number.isInteger(track.id) ? track.id : tracks.indexOf(track);
        const item = document.createElement("div");
        item.className = "track";
        item.innerHTML = `<span class="num">${visibleIndex + 1}</span><span class="name"></span><span class="duration">${formatTime(track.duration_ms)}</span>`;
        item.querySelector(".name").textContent = track.title;
        item.onclick = () => playTrack(trackIndex);
        const fav = document.createElement("button");
        fav.className = "fav" + (track.favorite ? " on" : "");
        fav.textContent = track.favorite ? "♥" : "♡";
        fav.onclick = (event) => {
          event.stopPropagation();
          toggleFavorite(trackIndex);
        };
        item.appendChild(fav);
        trackButtons[trackIndex] = item;
        library.appendChild(item);
      });
      updateActiveTrack(true);
    }

    function updateActiveTrack(force=false) {
      const activeIndex = Number.isInteger(status.current_index) ? status.current_index : null;
      if (!force && activeIndex === lastActiveIndex) return;
      if (lastActiveIndex !== null && trackButtons[lastActiveIndex]) {
        trackButtons[lastActiveIndex].classList.remove("active");
      }
      if (activeIndex !== null && trackButtons[activeIndex]) {
        trackButtons[activeIndex].classList.add("active");
      }
      lastActiveIndex = activeIndex;
    }

    function ensureAudioContext() {
      if (audioContext) return;
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      audioContext = new Ctx();
      audioSourceNode = audioContext.createMediaElementSource(mobileAudio);
      analyser = audioContext.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.82;
      audioSourceNode.connect(analyser);
      analyser.connect(audioContext.destination);
    }

    async function loadTrackIntoPhone(index, autoplay=true) {
      if (!(index >= 0 && index < tracks.length)) return;
      const sameTrack = Number(mobileAudio.dataset.trackIndex || "-1") === Number(index);
      ensureAudioContext();
      if (audioContext && audioContext.state === "suspended") {
        try { await audioContext.resume(); } catch (_err) {}
      }
      if (!sameTrack) {
        const blob = await requestBlob(mobileMediaUrl(index));
        if (mobileAudioUrl) URL.revokeObjectURL(mobileAudioUrl);
        mobileAudioUrl = URL.createObjectURL(blob);
        mobileAudio.src = mobileAudioUrl;
        mobileAudio.dataset.trackIndex = String(index);
      }
      mobileAudio.volume = Math.max(0, Math.min(1, Number(volume.value || 75) / 100));
      if (autoplay) {
        await mobileAudio.play();
      }
      await syncMobileState(true);
    }

    function stopMobileAudio(sync=true) {
      mobileAudio.pause();
      mobileAudio.currentTime = 0;
      if (sync) syncMobileState(true);
    }

    async function playTrack(index) {
      await request("/api/play", {method: "POST", body: JSON.stringify({token, index})});
      if (playbackTarget === "mobile") {
        await loadTrackIntoPhone(index, true);
      }
      pollStatus();
    }

    async function control(action) {
      if (playbackTarget === "mobile") {
        const activeIndex = Number.isInteger(status.current_index) ? status.current_index : Number(mobileAudio.dataset.trackIndex || "-1");
        if (action === "toggle") {
          if (mobileAudio.src) {
            if (mobileAudio.paused) {
              await mobileAudio.play();
            } else {
              mobileAudio.pause();
            }
            await request("/api/control", {method: "POST", body: JSON.stringify({token, action})});
            await syncMobileState(true);
          } else if (activeIndex >= 0) {
            await playTrack(activeIndex);
          } else if (tracks.length) {
            await playTrack(0);
          }
          return;
        }
        if ((action === "next" || action === "previous") && tracks.length) {
          const step = action === "previous" ? -1 : 1;
          const base = activeIndex >= 0 ? activeIndex : 0;
          const nextIndex = (base + step + tracks.length) % tracks.length;
          await request("/api/control", {method: "POST", body: JSON.stringify({token, action})});
          await playTrack(nextIndex);
          return;
        }
        if (action === "stop") {
          await request("/api/control", {method: "POST", body: JSON.stringify({token, action})});
          stopMobileAudio(true);
          return;
        }
      }
      await request("/api/control", {method: "POST", body: JSON.stringify({token, action})});
      pollStatus();
    }

    async function setVolume(value) {
      const number = Number(value);
      if (playbackTarget === "mobile") {
        mobileAudio.volume = Math.max(0, Math.min(1, number / 100));
        await syncMobileState();
      }
      await request("/api/volume", {method: "POST", body: JSON.stringify({token, volume: number})});
    }

    async function seekTo(value) {
      const positionMs = Number(value);
      if (playbackTarget === "mobile" && mobileAudio.src) {
        mobileAudio.currentTime = Math.max(0, positionMs / 1000);
        await syncMobileState(true);
      }
      await request("/api/seek", {method: "POST", body: JSON.stringify({token, position_ms: positionMs})});
      pollStatus();
    }

    async function setOutputDevice(value) {
      await request("/api/output", {method: "POST", body: JSON.stringify({token, device: value})});
      pollStatus();
    }

    async function toggleFavorite(index) {
      await request("/api/favorite", {method: "POST", body: JSON.stringify({token, index})});
      window.setTimeout(loadLibrary, 220);
      pollStatus();
    }

    async function sendVisualizer(action, pos) {
      if (!token || !pos) return;
      const now = performance.now();
      if (action === "pulse" && now - lastVizSend < 130) return;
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

    function captureLocalVisualizer() {
      if (playbackTarget !== "mobile" || !analyser) return {levels: [], pulse: 0.04, frame_ms: 16, pointer: null, ripples: []};
      const bins = new Uint8Array(analyser.frequencyBinCount);
      analyser.getByteFrequencyData(bins);
      const slices = 64;
      const values = [];
      for (let i = 0; i < slices; i++) {
        const start = Math.floor(i * bins.length / slices);
        const end = Math.max(start + 1, Math.floor((i + 1) * bins.length / slices));
        let sum = 0;
        for (let j = start; j < end; j++) sum += bins[j];
        values.push(Math.max(0, Math.min(1, (sum / (end - start)) / 255)));
      }
      localLevels = values;
      localPulse = Math.max(...values, 0.04);
      return {levels: values, pulse: localPulse, frame_ms: 16, pointer: null, ripples: []};
    }

    async function syncMobileState(force=false) {
      if (!token || playbackTarget !== "mobile") return;
      const now = performance.now();
      if (!force && now - lastMobileSyncAt < 240) return;
      lastMobileSyncAt = now;
      const trackIndex = Number(mobileAudio.dataset.trackIndex || "-1");
      const track = trackIndex >= 0 && trackIndex < tracks.length ? tracks[trackIndex] : null;
      try {
        await request("/api/mobile_sync", {
          method: "POST",
          body: JSON.stringify({
            token,
            current_index: trackIndex >= 0 ? trackIndex : null,
            title: track ? track.title : "",
            playing: !mobileAudio.paused && !mobileAudio.ended && !!mobileAudio.src,
            paused: mobileAudio.paused && !!mobileAudio.src && !mobileAudio.ended,
            position_ms: Math.round((mobileAudio.currentTime || 0) * 1000),
            length_ms: Math.round((Number.isFinite(mobileAudio.duration) ? mobileAudio.duration : 0) * 1000),
            state: !mobileAudio.src ? "Готово" : (mobileAudio.paused ? "Пауза" : "Играет"),
            visualizer: captureLocalVisualizer(),
          }),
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
      const values = playbackTarget === "mobile" ? ["Телефон"] : (devices || []);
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
      const chosen = playbackTarget === "mobile" ? "Телефон" : selected;
      if (chosen && outputDevice.value !== chosen) outputDevice.value = chosen;
    }

    async function pollStatus() {
      if (!token) return;
      try {
        status = await request(`/api/status?token=${encodeURIComponent(token)}`);
        playbackTarget = status.playback_target === "pc" ? "pc" : "mobile";
        updateTargetButtons();
        trackTitle.textContent = status.title || "Выберите трек";
        trackMeta.textContent = `${status.position_text || "0:00"} / ${status.length_text || "0:00"} · ${status.state || "готово"}`;
        const ratio = status.length_ms ? Math.max(0, Math.min(100, status.position_ms / status.length_ms * 100)) : 0;
        progress.style.width = ratio + "%";
        timeline.max = Math.max(1, status.length_ms || 1);
        if (!isSeeking) {
          timeline.value = Math.max(0, status.position_ms || 0);
          timelineValue.textContent = status.position_text || "0:00";
        }
        if (!isChangingVolume) {
          volume.value = status.volume ?? 75;
          volumeValue.textContent = `${volume.value}%`;
        }
        renderOutputDevices(status.output_devices, status.output_device);
        const fridayReply = status.friday_reply || {};
        if (fridayReply.id && fridayReply.id !== lastFridayReplyId) {
          lastFridayReplyId = fridayReply.id;
          localStorage.setItem("holyFridayReplyId", String(lastFridayReplyId));
          window.dispatchEvent(new CustomEvent("holyFridayReply", {detail: fridayReply}));
        }
        const incomingRipples = (status.visualizer && status.visualizer.ripples) || [];
        if (incomingRipples.length) remoteRipples = incomingRipples.slice(-8).map((r) => ({...r}));
        playBtn.textContent = status.playing ? "Пауза" : "Play";
        if (playbackTarget === "mobile" && status.current_index !== null && !mobileAudio.src && status.playing) {
          loadTrackIntoPhone(status.current_index, true).catch(() => {});
        }
        renderLibrary();
        renderSearchResults();
      } catch (err) {
        conn.textContent = "";
      }
    }

    async function pollStatusFast() {
      await pollStatus();
      if (token) statusTimer = window.setTimeout(pollStatusFast, STATUS_MS);
    }

    function addRipple(x, y, strength=1) {
      ripples.push({x, y, age: 0, life: 46, strength});
      ripples = ripples.slice(-10);
    }

    function pointerPos(event) {
      const rect = canvas.getBoundingClientRect();
      const point = event.touches ? event.touches[0] : event;
      return {x: point.clientX - rect.left, y: point.clientY - rect.top};
    }

    function draw() {
      if (document.hidden) {
        requestAnimationFrame(draw);
        return;
      }
      const w = vizWidth;
      const h = vizHeight;
      const now = performance.now();
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#151518";
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = "#1b1b1d";
      ctx.lineWidth = 1;
      [h/2 - 24, h/2, h/2 + 24].forEach(y => {
        ctx.beginPath(); ctx.moveTo(18, y); ctx.lineTo(w - 18, y); ctx.stroke();
      });

      const levels = playbackTarget === "mobile" ? localLevels : ((status.visualizer && status.visualizer.levels) || []);
      const slices = Math.max(30, Math.min(46, Math.floor(w / 8)));
      const center = h / 2;
      const upper = [];
      const lower = [];
      const activePointer = touch;
      const basePulse = playbackTarget === "mobile" ? localPulse : (status.visualizer?.pulse || 0.04);
      const pulse = Math.max(basePulse, ripples.length * 0.02, remoteRipples.length * 0.02, activePointer ? 0.16 : 0);
      const allRipples = [];
      for (const r of ripples) allRipples.push(r);
      for (const r of remoteRipples) allRipples.push({x: r.x * w, y: r.y * h, age: r.age, life: r.life, strength: r.strength});

      for (let i = 0; i < slices; i++) {
        const x = 18 + i * ((w - 36) / Math.max(1, slices - 1));
        const level = levels.length ? levels[Math.floor(i / slices * levels.length)] || 0 : 0.03 + Math.sin(now / 220 + i) * 0.015;
        let interaction = 0;
        if (activePointer) {
          const d = Math.abs(x - activePointer.x);
          interaction += Math.max(0, 1 - d / Math.max(90, w * 0.24)) * 0.52;
        }
        for (const r of allRipples) {
          const radius = r.age * 7.2;
          const ring = Math.max(0, 1 - Math.abs(Math.abs(x - r.x) - radius) / 34);
          interaction += ring * r.strength * Math.max(0, 1 - r.age / r.life) * 0.5;
        }
        const wave = Math.sin(i * 0.42 + now / 260) * 4;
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

      requestAnimationFrame(draw);
    }

    el("pairBtn").onclick = pair;
    el("loginBtn").onclick = login;
    el("registerBtn").onclick = registerUser;
    logoutBtn.onclick = logout;
    el("refreshBtn").onclick = loadLibrary;
    searchBtn.onclick = runSearch;
    searchQuery.onkeydown = (event) => { if (event.key === "Enter") runSearch(); };
    targetMobileBtn.onclick = () => setPlaybackTarget("mobile");
    targetPcBtn.onclick = () => setPlaybackTarget("pc");
    favFilterBtn.onclick = () => {
      favoriteOnly = !favoriteOnly;
      renderLibrary();
    };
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
    mobileAudio.addEventListener("timeupdate", () => syncMobileState());
    mobileAudio.addEventListener("play", () => syncMobileState(true));
    mobileAudio.addEventListener("pause", () => syncMobileState(true));
    mobileAudio.addEventListener("ended", async () => {
      await request("/api/control", {method: "POST", body: JSON.stringify({token, action: "next"})}).catch(() => {});
      if (tracks.length) {
        const activeIndex = Number(mobileAudio.dataset.trackIndex || "-1");
        const nextIndex = activeIndex >= 0 ? (activeIndex + 1) % tracks.length : 0;
        playTrack(nextIndex).catch(() => {});
      } else {
        syncMobileState(true);
      }
    });
    codeInput.onkeydown = (event) => { if (event.key === "Enter") pair(); };
    if (authUsername) authUsername.onkeydown = (event) => { if (event.key === "Enter") login(); };
    if (authPassword) authPassword.onkeydown = (event) => { if (event.key === "Enter") login(); };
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
    (async () => {
      if (AUTH_REQUIRED) {
        if (await loadCurrentUser()) {
          if (token) {
            showRemote();
          } else {
            await pair();
          }
        } else {
          showAuth();
        }
        return;
      }
      if (token) showRemote();
    })();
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
