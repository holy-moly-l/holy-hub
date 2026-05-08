from __future__ import annotations

import csv
import json
import os
import re
import subprocess
from dataclasses import dataclass


CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STEAM_COMMON_REDISTRIBUTABLES_APP_ID = "228980"
CODEX_APP_ID = r"shell:AppsFolder\OpenAI.Codex_2p2nqsd0c76g0!App"


@dataclass(frozen=True)
class SteamGame:
    app_id: str
    name: str
    install_dir: str
    library_path: str
    icon_path: str


@dataclass(frozen=True)
class WorkApp:
    app_id: str
    title: str
    path: str
    icon_text: str


@dataclass(frozen=True)
class PcLoadStatus:
    cpu_percent: int | None
    gpu_percent: int | None
    miner_warning: str
    suspicious_processes: tuple[str, ...]


ALLOWED_PROCESS_KEYWORDS = (
    "holy hub",
    "run_assistant",
    "run_electron",
    "start_holyhub_electron",
    "app_electron",
    "steelseries",
    "steelseriesgg",
    "discord",
    "telegram",
    "tgwsproxy",
    "tgwsproxy_windows",
    "steam",
    "steamwebhelper",
    "nvidia",
    "nvcontainer",
    "nvdisplay",
    "nvsphelper",
    "zapret",
    "winws",
    "nfqws",
    "goodbyedpi",
)
SYSTEM_PROCESS_NAMES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "winlogon.exe",
    "dwm.exe",
    "sihost.exe",
    "explorer.exe",
    "taskhostw.exe",
    "searchindexer.exe",
    "searchhost.exe",
    "runtimebroker.exe",
    "startmenuexperiencehost.exe",
    "securityhealthservice.exe",
    "audiodg.exe",
    "wudfhost.exe",
    "spoolsv.exe",
}
MINER_KEYWORDS = (
    "xmrig",
    "xmr-stak",
    "nanominer",
    "nbminer",
    "lolminer",
    "t-rex",
    "trex",
    "teamredminer",
    "phoenixminer",
    "claymore",
    "gminer",
    "ethminer",
    "miner",
    "stratum",
    "cryptonight",
)


def run_hidden(args: list[str], cwd: str | None = None) -> None:
    subprocess.Popen(args, cwd=cwd, shell=False, creationflags=CREATE_NO_WINDOW)


def run_hidden_capture(args: list[str], timeout: int = 10) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        creationflags=CREATE_NO_WINDOW,
    )


def find_steam_root() -> str | None:
    candidates = [
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Steam"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Steam"),
        os.path.join(os.path.expanduser("~"), "AppData", "Local", "Steam"),
    ]
    for candidate in candidates:
        if os.path.isfile(os.path.join(candidate, "steam.exe")):
            return os.path.abspath(candidate)
    return None


def decode_vdf_path(path: str) -> str:
    return path.replace("\\\\", "\\")


def get_steam_libraries() -> list[str]:
    steam_root = find_steam_root()
    if not steam_root:
        return []

    libraries = [steam_root]
    library_vdf = os.path.join(steam_root, "steamapps", "libraryfolders.vdf")
    try:
        with open(library_vdf, "r", encoding="utf-8", errors="replace") as library_file:
            text = library_file.read()
    except OSError:
        return libraries

    for match in re.finditer(r'"path"\s+"([^"]+)"', text):
        path = os.path.abspath(decode_vdf_path(match.group(1)))
        if path not in libraries:
            libraries.append(path)
    return libraries


def get_steam_icon_path(app_id: str) -> str:
    steam_root = find_steam_root()
    if not steam_root:
        return ""
    icon_path = os.path.join(steam_root, "appcache", "librarycache", app_id, "logo.png")
    return icon_path if os.path.isfile(icon_path) else ""


def read_acf_value(text: str, key: str) -> str:
    match = re.search(rf'"{re.escape(key)}"\s+"([^"]*)"', text)
    return match.group(1).strip() if match else ""


def list_steam_games() -> list[SteamGame]:
    games: list[SteamGame] = []
    for library_path in get_steam_libraries():
        steamapps = os.path.join(library_path, "steamapps")
        if not os.path.isdir(steamapps):
            continue
        try:
            manifests = os.listdir(steamapps)
        except OSError:
            continue

        for filename in manifests:
            if not filename.startswith("appmanifest_") or not filename.endswith(".acf"):
                continue
            manifest_path = os.path.join(steamapps, filename)
            try:
                with open(manifest_path, "r", encoding="utf-8", errors="replace") as manifest_file:
                    text = manifest_file.read()
            except OSError:
                continue

            app_id = read_acf_value(text, "appid")
            name = read_acf_value(text, "name")
            install_dir = read_acf_value(text, "installdir")
            if not app_id or not name or app_id == STEAM_COMMON_REDISTRIBUTABLES_APP_ID:
                continue
            games.append(
                SteamGame(
                    app_id=app_id,
                    name=name,
                    install_dir=install_dir,
                    library_path=library_path,
                    icon_path=get_steam_icon_path(app_id),
                )
            )

    return sorted(games, key=lambda game: game.name.lower())


def launch_steam_game(game: SteamGame) -> str:
    os.startfile(f"steam://rungameid/{game.app_id}")  # type: ignore[attr-defined]
    return f"Запускаю игру: {game.name}."


def first_existing_path(candidates: list[str]) -> str:
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return ""


def get_work_apps() -> list[WorkApp]:
    home = os.path.expanduser("~")
    local_app_data = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    app_data = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    windows_apps = os.path.join(local_app_data, "Microsoft", "WindowsApps")
    vscode_path = first_existing_path(
        [
            os.path.join(local_app_data, "Programs", "Microsoft VS Code", "Code.exe"),
            os.path.join(local_app_data, "Programs", "Microsoft VS Code", "bin", "code.cmd"),
        ]
    )
    telegram_path = first_existing_path(
        [
            os.path.join(app_data, "Telegram Desktop", "Telegram.exe"),
            os.path.join(home, "Desktop", "Telegram.lnk"),
            os.path.join(windows_apps, "Telegram.exe"),
        ]
    )
    codex_path = CODEX_APP_ID

    apps = [
        WorkApp(app_id="codex", title="Codex", path=codex_path, icon_text="CX"),
        WorkApp(app_id="telegram", title="Telegram", path=telegram_path, icon_text="TG"),
        WorkApp(app_id="vscode", title="VS Code", path=vscode_path, icon_text="VS"),
    ]
    return apps


def launch_work_app(app: WorkApp) -> str:
    if app.app_id == "codex":
        run_hidden(["explorer.exe", app.path])
        return "Открываю Codex."
    if app.path:
        os.startfile(app.path)  # type: ignore[attr-defined]
        return f"Открываю {app.title}."
    return f"{app.title} не найден."


def launch_work_apps() -> list[str]:
    return [launch_work_app(app) for app in get_work_apps()]


def get_cpu_load_percent() -> int | None:
    try:
        completed = run_hidden_capture(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average",
            ],
            timeout=8,
        )
    except Exception:
        return None
    output = (completed.stdout or "").strip().replace(",", ".")
    try:
        return int(round(float(output)))
    except ValueError:
        return None


def find_nvidia_smi() -> str:
    candidates = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe"),
        "nvidia-smi.exe",
    ]
    for candidate in candidates:
        if candidate == "nvidia-smi.exe" or os.path.isfile(candidate):
            return candidate
    return ""


def get_gpu_load_percent() -> int | None:
    nvidia_smi = find_nvidia_smi()
    if not nvidia_smi:
        return None
    try:
        completed = run_hidden_capture(
            [nvidia_smi, "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            timeout=8,
        )
    except Exception:
        return None
    values: list[int] = []
    for line in (completed.stdout or "").splitlines():
        try:
            values.append(int(line.strip()))
        except ValueError:
            continue
    if not values:
        return None
    return max(values)


def process_snapshot() -> list[dict]:
    command = (
        "Get-CimInstance Win32_Process | "
        "Select-Object ProcessId,Name,ExecutablePath,CommandLine | ConvertTo-Json -Compress"
    )
    try:
        completed = run_hidden_capture(["powershell", "-NoProfile", "-Command", command], timeout=15)
    except Exception:
        return []
    text = (completed.stdout or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def tasklist_process_names() -> list[str]:
    try:
        completed = run_hidden_capture(["tasklist", "/FO", "CSV", "/NH"], timeout=8)
    except Exception:
        return []
    names: list[str] = []
    for row in csv.reader((completed.stdout or "").splitlines()):
        if row:
            names.append(row[0])
    return names


def is_allowed_process(process: dict) -> bool:
    pid = int(process.get("ProcessId") or 0)
    name = str(process.get("Name") or "").lower()
    path = str(process.get("ExecutablePath") or "").lower()
    command = str(process.get("CommandLine") or "").lower()
    merged = f"{name} {path} {command}"
    current_pid = os.getpid()
    parent_pid = os.getppid()
    if pid in {0, 4, current_pid, parent_pid}:
        return True
    if name in SYSTEM_PROCESS_NAMES:
        return True
    if path.startswith(os.environ.get("WINDIR", r"C:\Windows").lower()):
        return True
    return any(keyword in merged for keyword in ALLOWED_PROCESS_KEYWORDS)


def is_close_candidate(process: dict) -> bool:
    pid = int(process.get("ProcessId") or 0)
    name = str(process.get("Name") or "").lower()
    path = str(process.get("ExecutablePath") or "")
    if pid <= 4 or not name or not path:
        return False
    if is_allowed_process(process):
        return False
    return True


def close_everything_except_allowed() -> list[str]:
    closed: list[str] = []
    for process in process_snapshot():
        if not is_close_candidate(process):
            continue
        pid = int(process.get("ProcessId") or 0)
        name = str(process.get("Name") or f"PID {pid}")
        try:
            completed = run_hidden_capture(["taskkill", "/PID", str(pid), "/T", "/F"], timeout=8)
        except Exception as exc:  # pylint: disable=broad-except
            closed.append(f"{name}: не закрыл ({exc})")
            continue
        if completed.returncode == 0:
            closed.append(f"{name}: закрыт")
        else:
            error = (completed.stderr or completed.stdout or "ошибка taskkill").strip()
            closed.append(f"{name}: не закрыл ({error})")
    return closed


def detect_suspicious_miners(cpu_percent: int | None = None, gpu_percent: int | None = None) -> tuple[str, ...]:
    suspects: list[str] = []
    for name in tasklist_process_names():
        lowered = name.lower()
        if any(keyword in lowered for keyword in MINER_KEYWORDS):
            suspects.append(name)
    if not suspects and (cpu_percent or 0) >= 85 and (gpu_percent or 0) >= 70:
        suspects.append("Высокая одновременная нагрузка CPU/GPU без известного процесса-майнера")
    return tuple(dict.fromkeys(suspects))


def get_pc_load_status() -> PcLoadStatus:
    cpu_percent = get_cpu_load_percent()
    gpu_percent = get_gpu_load_percent()
    suspicious = detect_suspicious_miners(cpu_percent, gpu_percent)
    if suspicious:
        warning = "Есть подозрение на майнер: " + ", ".join(suspicious[:5])
    else:
        warning = "Явных признаков майнера не вижу."
    return PcLoadStatus(
        cpu_percent=cpu_percent,
        gpu_percent=gpu_percent,
        miner_warning=warning,
        suspicious_processes=suspicious,
    )
