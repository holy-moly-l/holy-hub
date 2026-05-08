from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
APP_ELECTRON_DIR = PROJECT_ROOT / "app_electron"
BRIDGE_SCRIPT = APP_ELECTRON_DIR / "backend_bridge" / "bridge.py"


def npm_command() -> str:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        raise RuntimeError("npm was not found. Install Node.js LTS and run npm install in app_electron.")
    return npm


def run_backend_health(python_exe: str) -> None:
    result = subprocess.run(
        [python_exe, str(BRIDGE_SCRIPT), "app.getAppStatus"],
        cwd=PROJECT_ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=20,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Python backend bridge health check failed.\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Python backend bridge returned invalid JSON: {exc}\n{result.stdout}") from exc
    if not payload.get("ok"):
        raise RuntimeError(f"Python backend bridge is unhealthy: {json.dumps(payload, ensure_ascii=False)}")


def terminate_process(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    process.terminate()


def main() -> int:
    parser = argparse.ArgumentParser(description="Start Holy Hub Electron desktop shell.")
    parser.add_argument(
        "--mode",
        choices=("dev", "preview"),
        default="dev",
        help="dev starts Vite + Electron. preview starts built frontend preview only.",
    )
    parser.add_argument(
        "--skip-health-check",
        action="store_true",
        help="Skip the Python backend bridge health check.",
    )
    args = parser.parse_args()

    if not APP_ELECTRON_DIR.is_dir():
        print(f"app_electron was not found: {APP_ELECTRON_DIR}", file=sys.stderr)
        return 1
    if not BRIDGE_SCRIPT.is_file():
        print(f"backend bridge was not found: {BRIDGE_SCRIPT}", file=sys.stderr)
        return 1

    python_exe = sys.executable
    try:
        npm = npm_command()
        if not args.skip_health_check:
            run_backend_health(python_exe)
    except Exception as exc:  # noqa: BLE001 - launcher should report concise startup failures.
        print(str(exc), file=sys.stderr)
        return 1

    env = os.environ.copy()
    env["HOLY_HUB_PYTHON"] = python_exe
    env.setdefault("VITE_DEV_SERVER_URL", "http://127.0.0.1:5173")

    script = "electron:dev" if args.mode == "dev" else "preview"
    command = [npm, "run", script]

    print("Holy Hub Electron launcher")
    print(f"Project: {PROJECT_ROOT}")
    print(f"Python backend bridge: {BRIDGE_SCRIPT}")
    print(f"HOLY_HUB_PYTHON={python_exe}")
    print(f"Command: {' '.join(command)}")
    print()

    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    process = subprocess.Popen(
        command,
        cwd=APP_ELECTRON_DIR,
        env=env,
        text=True,
        creationflags=creationflags,
    )

    def handle_signal(signum: int, _frame: object) -> None:
        print(f"\nStopping Holy Hub Electron launcher after signal {signum}...")
        terminate_process(process)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    try:
        return process.wait()
    finally:
        terminate_process(process)


if __name__ == "__main__":
    raise SystemExit(main())
