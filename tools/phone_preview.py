from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ADB = PROJECT_ROOT / "tools" / "android-sdk" / "platform-tools" / "adb.exe"
PACKAGE = "com.holyhub.remote"
ACTIVITY = f"{PACKAGE}/.MainActivity"


PAGE = """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Holy Hub Phone Preview</title>
  <style>
    :root { color-scheme: dark; }
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      grid-template-columns: minmax(320px, 430px) minmax(260px, 1fr);
      gap: 18px;
      padding: 18px;
      background: #111;
      color: #f2f0ed;
      font-family: Segoe UI, system-ui, sans-serif;
      box-sizing: border-box;
    }
    .phone {
      align-self: start;
      background: #050505;
      border: 1px solid #3c3c40;
      border-radius: 18px;
      padding: 10px;
      box-shadow: 0 18px 60px rgba(0,0,0,.35);
    }
    img {
      display: block;
      width: 100%;
      max-height: calc(100vh - 58px);
      object-fit: contain;
      border-radius: 10px;
      cursor: crosshair;
      background: #000;
    }
    aside {
      align-self: start;
      display: grid;
      gap: 12px;
      max-width: 560px;
    }
    h1 { margin: 0 0 2px; font-size: 24px; }
    p { margin: 0; color: #aaa6a0; line-height: 1.45; }
    .panel {
      border: 1px solid #3c3c40;
      border-radius: 10px;
      background: #1b1b1d;
      padding: 14px;
    }
    .row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
    button, input {
      min-height: 38px;
      border-radius: 8px;
      border: 1px solid #3c3c40;
      background: #222224;
      color: #f2f0ed;
      font: inherit;
      padding: 8px 12px;
      box-sizing: border-box;
    }
    button.primary { background: #d96459; border-color: #d96459; font-weight: 700; }
    input { width: min(100%, 360px); }
    code { color: #ead8b7; }
    #status { color: #ead8b7; min-height: 20px; }
    @media (max-width: 760px) {
      body { grid-template-columns: 1fr; padding: 10px; }
      img { max-height: none; }
    }
  </style>
</head>
<body>
  <main class="phone">
    <img id="screen" src="/screenshot.png" alt="Экран телефона">
  </main>
  <aside>
    <section class="panel">
      <h1>Holy Hub Phone Preview</h1>
      <p>Кликай прямо по экрану телефона. Клик уйдет на подключенный Android через <code>adb input tap</code>.</p>
      <div class="row">
        <button class="primary" onclick="launch()">Запустить</button>
        <button onclick="key('BACK')">Назад</button>
        <button onclick="key('HOME')">Домой</button>
        <button onclick="key('APP_SWITCH')">Недавние</button>
        <button onclick="refreshNow()">Обновить</button>
      </div>
    </section>
    <section class="panel">
      <p>Ввод текста в активное поле телефона:</p>
      <div class="row">
        <input id="text" placeholder="Текст для ввода">
        <button onclick="typeText()">Ввести</button>
      </div>
    </section>
    <section class="panel">
      <p id="status">Готово.</p>
    </section>
  </aside>
  <script>
    const img = document.getElementById("screen");
    const status = document.getElementById("status");
    let busy = false;
    let loading = false;

    function setStatus(text) { status.textContent = text; }
    function refreshNow() {
      if (busy || loading) return;
      loading = true;
      img.src = "/screenshot.png?t=" + Date.now();
    }
    img.addEventListener("load", () => { loading = false; });
    img.addEventListener("error", () => { loading = false; });
    setInterval(refreshNow, 420);

    img.addEventListener("click", async (event) => {
      const rect = img.getBoundingClientRect();
      const x = Math.round((event.clientX - rect.left) * img.naturalWidth / rect.width);
      const y = Math.round((event.clientY - rect.top) * img.naturalHeight / rect.height);
      busy = true;
      setStatus(`Тап ${x}, ${y}`);
      await fetch("/tap", {method: "POST", body: JSON.stringify({x, y})});
      setTimeout(() => { busy = false; refreshNow(); }, 120);
    });

    async function key(name) {
      setStatus(`Клавиша ${name}`);
      await fetch("/key", {method: "POST", body: JSON.stringify({name})});
      setTimeout(refreshNow, 120);
    }

    async function typeText() {
      const value = document.getElementById("text").value;
      setStatus("Ввод текста...");
      await fetch("/text", {method: "POST", body: JSON.stringify({text: value})});
      setTimeout(refreshNow, 120);
    }

    async function launch() {
      setStatus("Запускаю приложение...");
      await fetch("/launch", {method: "POST"});
      setTimeout(refreshNow, 900);
    }
  </script>
</body>
</html>
"""


class PhonePreviewHandler(BaseHTTPRequestHandler):
    server: "PhonePreviewServer"

    def log_message(self, _format: str, *_args: object) -> None:
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_bytes(PAGE.encode("utf-8"), "text/html; charset=utf-8")
            return
        if parsed.path == "/screenshot.png":
            try:
                image = self.server.screenshot()
                self.send_bytes(image, "image/png", cache=False)
            except Exception as exc:  # pylint: disable=broad-except
                self.send_json({"ok": False, "error": str(exc)}, status=500)
            return
        self.send_json({"ok": False, "error": "not found"}, status=404)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        payload = self.read_json()
        try:
            if parsed.path == "/tap":
                self.server.adb(["shell", "input", "tap", str(int(payload.get("x", 0))), str(int(payload.get("y", 0)))])
                self.send_json({"ok": True})
                return
            if parsed.path == "/key":
                name = str(payload.get("name", "BACK")).upper()
                self.server.adb(["shell", "input", "keyevent", name])
                self.send_json({"ok": True})
                return
            if parsed.path == "/text":
                self.server.input_text(str(payload.get("text", "")))
                self.send_json({"ok": True})
                return
            if parsed.path == "/launch":
                self.server.launch_app()
                self.send_json({"ok": True})
                return
        except Exception as exc:  # pylint: disable=broad-except
            self.send_json({"ok": False, "error": str(exc)}, status=500)
            return
        self.send_json({"ok": False, "error": "not found"}, status=404)

    def read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def send_json(self, payload: dict[str, object], status: int = 200) -> None:
        self.send_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status=status)

    def send_bytes(self, payload: bytes, content_type: str, status: int = 200, cache: bool = True) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        if not cache:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)


class PhonePreviewServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], adb_path: Path, serial: str, autologin: bool) -> None:
        super().__init__(address, PhonePreviewHandler)
        self.adb_path = adb_path
        self.serial = serial
        self.autologin = autologin
        self.lock = threading.Lock()
        self.screenshot_lock = threading.Lock()
        self.cached_screenshot = b""
        self.cached_screenshot_at = 0.0

    def adb_base(self) -> list[str]:
        command = [str(self.adb_path)]
        if self.serial:
            command.extend(["-s", self.serial])
        return command

    def adb(self, args: list[str], timeout: int = 12) -> str:
        with self.lock:
            completed = subprocess.run(
                self.adb_base() + args,
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        return completed.stdout

    def adb_bytes(self, args: list[str], timeout: int = 12) -> bytes:
        with self.lock:
            completed = subprocess.run(
                self.adb_base() + args,
                check=True,
                capture_output=True,
                timeout=timeout,
            )
        return completed.stdout

    def screenshot(self) -> bytes:
        if self.cached_screenshot and time.monotonic() - self.cached_screenshot_at < 0.24:
            return self.cached_screenshot
        acquired = self.screenshot_lock.acquire(blocking=False)
        if not acquired:
            if self.cached_screenshot:
                return self.cached_screenshot
            with self.screenshot_lock:
                return self.cached_screenshot
        try:
            image = self.adb_bytes(["exec-out", "screencap", "-p"], timeout=4)
            if image:
                self.cached_screenshot = image
                self.cached_screenshot_at = time.monotonic()
            return self.cached_screenshot
        finally:
            self.screenshot_lock.release()

    def launch_app(self) -> None:
        self.adb(["shell", "am", "force-stop", PACKAGE])
        command = ["shell", "am", "start", "-n", ACTIVITY]
        if self.autologin:
            command.extend(["--ez", "autologin", "true", "--es", "autologin_user", "holymoly", "--es", "autologin_password", "1111"])
        self.adb(command)

    def input_text(self, value: str) -> None:
        if not value:
            return
        escaped = value.replace("\\", "\\\\").replace(" ", "%s").replace("'", "\\'")
        self.adb(["shell", "input", "text", escaped])


def main() -> int:
    parser = argparse.ArgumentParser(description="Open a browser-based ADB preview for Holy Hub Remote.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8799)
    parser.add_argument("--adb", type=Path, default=DEFAULT_ADB)
    parser.add_argument("--serial", default="")
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--no-autologin", action="store_true")
    args = parser.parse_args()

    if not args.adb.exists():
        print(f"ADB not found: {args.adb}", file=sys.stderr)
        return 2

    server = PhonePreviewServer((args.host, args.port), args.adb, args.serial, autologin=not args.no_autologin)
    url = f"http://{args.host}:{args.port}/"
    print(f"Holy Hub phone preview: {url}")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
