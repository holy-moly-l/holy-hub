from __future__ import annotations

import os
import ipaddress
import re
import subprocess
import threading
import time
from pathlib import Path
from urllib import error, request


CLOUDFLARED_DOWNLOAD_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
)
TRYCLOUDFLARE_PATTERN = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")


class CloudflareQuickTunnel:
    def __init__(self, tools_dir: str | Path = "tools") -> None:
        self.tools_dir = Path(tools_dir)
        self.binary_path = self.tools_dir / "cloudflared.exe"
        self.process: subprocess.Popen[str] | None = None
        self.url = ""
        self.output: list[str] = []
        self._ready = threading.Event()
        self._connected = threading.Event()
        self._lock = threading.Lock()

    def ensure_binary(self) -> str:
        path_value = self.find_on_path()
        if path_value:
            return path_value
        if self.binary_path.exists():
            return str(self.binary_path)

        self.tools_dir.mkdir(parents=True, exist_ok=True)
        temp_path = self.binary_path.with_suffix(".download")
        request.urlretrieve(CLOUDFLARED_DOWNLOAD_URL, temp_path)
        os.replace(temp_path, self.binary_path)
        return str(self.binary_path)

    def find_on_path(self) -> str:
        for directory in os.environ.get("PATH", "").split(os.pathsep):
            if not directory:
                continue
            candidate = Path(directory) / "cloudflared.exe"
            if candidate.exists():
                return str(candidate)
        return ""

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self, target_url: str, timeout_seconds: float = 45.0) -> str:
        if self.is_running() and self.url:
            return self.url
        self.stop()

        executable = self.ensure_binary()
        self.url = ""
        self.output.clear()
        self._ready.clear()
        self._connected.clear()
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        command = [
            executable,
            "tunnel",
            "--url",
            target_url,
            "--edge-ip-version",
            "4",
            "--protocol",
            "http2",
            "--no-autoupdate",
        ]
        bind_address = self.preferred_bind_address()
        if bind_address:
            command[2:2] = ["--edge-bind-address", bind_address]

        self.process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
        )
        threading.Thread(target=self._read_output, daemon=True).start()

        if not self._ready.wait(timeout_seconds):
            last_output = self.last_output()
            self.stop()
            raise RuntimeError(f"Cloudflare не вернул ссылку за {int(timeout_seconds)} секунд. {last_output}")
        if not self._connected.wait(40):
            last_output = self.last_output()
            self.stop()
            raise RuntimeError(f"Cloudflare выдал ссылку, но туннель не подключился к edge. {last_output}")
        self.wait_until_public_url_works(timeout_seconds=10.0, fatal=False)
        return self.url

    def preferred_bind_address(self) -> str:
        candidates: list[ipaddress.IPv4Address] = []
        try:
            hostname = os.environ.get("COMPUTERNAME") or ""
            for value in {item[4][0] for item in __import__("socket").getaddrinfo(hostname, None, __import__("socket").AF_INET)}:
                try:
                    candidates.append(ipaddress.IPv4Address(value))
                except ipaddress.AddressValueError:
                    continue
        except OSError:
            return ""
        for address in candidates:
            text = str(address)
            if text.startswith(("192.168.", "10.")):
                return text
        for address in candidates:
            if address.is_private and not str(address).startswith(("127.", "100.", "172.18.", "26.")):
                return str(address)
        return ""

    def wait_until_public_url_works(self, timeout_seconds: float = 25.0, fatal: bool = True) -> bool:
        deadline = time.monotonic() + timeout_seconds
        last_error = ""
        while time.monotonic() < deadline:
            try:
                req = request.Request(self.url, headers={"User-Agent": "Holy-Hub-Cloudflare-Check"})
                with request.urlopen(req, timeout=6) as response:
                    body = response.read(4096).decode("utf-8", errors="replace")
                    status = getattr(response, "status", 0)
                if 200 <= status < 500 and "Error 1033" not in body and "Cloudflare Tunnel error" not in body:
                    return True
                last_error = f"Cloudflare вернул страницу ошибки, HTTP {status}."
            except error.HTTPError as exc:
                detail = exc.read(2048).decode("utf-8", errors="replace")
                if exc.code in {401, 403, 404} and "Error 1033" not in detail:
                    return True
                last_error = f"HTTP {exc.code}: {detail[:160]}"
            except OSError as exc:
                last_error = str(exc)
            time.sleep(1.2)
        if fatal:
            raise RuntimeError(f"Cloudflare-ссылка появилась, но не стала рабочей. {last_error}")
        return False

    def stop(self) -> None:
        process = self.process
        self.process = None
        self._ready.clear()
        self._connected.clear()
        self.url = ""
        if not process or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=6)
        except subprocess.TimeoutExpired:
            process.kill()

    def last_output(self, limit: int = 5) -> str:
        with self._lock:
            lines = self.output[-limit:]
        return " ".join(line.strip() for line in lines if line.strip())

    def _read_output(self) -> None:
        process = self.process
        if not process or not process.stdout:
            return
        for line in process.stdout:
            with self._lock:
                self.output.append(line)
                self.output = self.output[-80:]
            match = TRYCLOUDFLARE_PATTERN.search(line)
            if match:
                self.url = match.group(0)
                self._ready.set()
            if "Registered tunnel connection" in line:
                self._connected.set()
