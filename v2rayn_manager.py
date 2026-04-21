from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass


PROCESS_NAMES = ("v2rayN.exe", "xray.exe", "v2ray.exe", "sing-box.exe", "mihomo.exe", "clash.exe")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class VpnRoute:
    route_id: str
    remarks: str
    enabled: bool
    is_active: bool
    sort: int


@dataclass(frozen=True)
class VpnStatus:
    root: str | None
    exe_path: str | None
    v2rayn_running: bool
    core_processes: tuple[str, ...]
    tun_enabled: bool
    tun_adapter_status: str
    system_proxy: str
    active_route: str


def run_command(args: list[str], timeout: int = 8) -> str:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return f"{completed.stdout}\n{completed.stderr}".strip()


def find_v2rayn_root() -> str | None:
    home = os.path.expanduser("~")
    candidates = [
        os.path.join(home, "Desktop", "v2rayN-windows-64"),
        os.path.join(home, "Desktop", "v2rayN"),
        os.path.join(home, "Downloads", "v2rayN-windows-64"),
        os.path.join(home, "Downloads", "v2rayN"),
        os.path.join(home, "Documents", "v2rayN-windows-64"),
        os.path.join(home, "Documents", "v2rayN"),
        os.path.join(os.getcwd(), "v2rayN-windows-64"),
        os.path.join(os.getcwd(), "v2rayN"),
    ]

    for candidate in candidates:
        exe_path = os.path.join(candidate, "v2rayN.exe")
        if os.path.isfile(exe_path):
            return os.path.abspath(candidate)

    for base in (os.path.join(home, "Desktop"), os.path.join(home, "Downloads"), os.path.join(home, "Documents")):
        if not os.path.isdir(base):
            continue
        try:
            entries = os.listdir(base)
        except OSError:
            continue
        for name in entries:
            if "v2ray" not in name.lower():
                continue
            candidate = os.path.join(base, name)
            exe_path = os.path.join(candidate, "v2rayN.exe")
            if os.path.isfile(exe_path):
                return os.path.abspath(candidate)
    return None


def get_exe_path(root: str | None) -> str | None:
    if not root:
        return None
    exe_path = os.path.join(root, "v2rayN.exe")
    return exe_path if os.path.isfile(exe_path) else None


def get_gui_config_path(root: str) -> str:
    return os.path.join(root, "guiConfigs", "guiNConfig.json")


def get_gui_db_path(root: str) -> str:
    return os.path.join(root, "guiConfigs", "guiNDB.db")


def load_gui_config(root: str) -> dict:
    config_path = get_gui_config_path(root)
    try:
        with open(config_path, "r", encoding="utf-8-sig") as config_file:
            data = json.load(config_file)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def is_process_running(process_name: str) -> bool:
    output = run_command(["tasklist", "/FI", f"IMAGENAME eq {process_name}"])
    return process_name.lower() in output.lower()


def get_running_core_processes() -> tuple[str, ...]:
    return tuple(name for name in PROCESS_NAMES[1:] if is_process_running(name))


def get_tun_adapter_status() -> str:
    command = (
        "Get-NetAdapter -ErrorAction SilentlyContinue | "
        "Where-Object { $_.Name -match 'tun|wintun|v2ray|sing|clash|mihomo' -or "
        "$_.InterfaceDescription -match 'tun|wintun|v2ray|sing|clash|mihomo' } | "
        "Select-Object -First 1 -ExpandProperty Status"
    )
    output = run_command(["powershell", "-NoProfile", "-Command", command], timeout=12).strip()
    return output.splitlines()[0].strip() if output else "не найден"


def get_system_proxy_status() -> str:
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            proxy_enabled = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
            proxy_server = ""
            try:
                proxy_server = str(winreg.QueryValueEx(key, "ProxyServer")[0])
            except OSError:
                pass
            auto_config = ""
            try:
                auto_config = str(winreg.QueryValueEx(key, "AutoConfigURL")[0])
            except OSError:
                pass
    except (OSError, ValueError):
        return "не удалось прочитать"

    if proxy_enabled:
        return f"включен: {proxy_server or 'без адреса'}"
    if auto_config:
        return f"PAC: {auto_config}"
    return "очищен"


def list_routes(root: str | None = None) -> list[VpnRoute]:
    v2rayn_root = root or find_v2rayn_root()
    if not v2rayn_root:
        return []

    db_path = get_gui_db_path(v2rayn_root)
    if not os.path.isfile(db_path):
        return []

    try:
        con = sqlite3.connect(db_path)
        rows = con.execute(
            "select Id, Remarks, Enabled, IsActive, Sort from RoutingItem order by Sort, Remarks"
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        try:
            con.close()
        except UnboundLocalError:
            pass

    routes: list[VpnRoute] = []
    for route_id, remarks, enabled, is_active, sort in rows:
        routes.append(
            VpnRoute(
                route_id=str(route_id),
                remarks=str(remarks or route_id),
                enabled=bool(enabled),
                is_active=bool(is_active),
                sort=int(sort or 0),
            )
        )
    return routes


def get_default_route(routes: list[VpnRoute]) -> VpnRoute | None:
    for route in routes:
        remarks = route.remarks.lower()
        if "v3" in remarks and ("global" in remarks or "全局" in remarks):
            return route
    for route in routes:
        remarks = route.remarks.lower()
        if "global" in remarks or "全局" in remarks:
            return route
    for route in routes:
        if route.is_active:
            return route
    return routes[0] if routes else None


def get_active_route_name(root: str | None) -> str:
    routes = list_routes(root)
    for route in routes:
        if route.is_active:
            return route.remarks
    return "не выбран"


def get_status(root: str | None = None) -> VpnStatus:
    v2rayn_root = root or find_v2rayn_root()
    exe_path = get_exe_path(v2rayn_root)
    config = load_gui_config(v2rayn_root) if v2rayn_root else {}
    tun_item = config.get("TunModeItem") if isinstance(config.get("TunModeItem"), dict) else {}
    return VpnStatus(
        root=v2rayn_root,
        exe_path=exe_path,
        v2rayn_running=is_process_running("v2rayN.exe"),
        core_processes=get_running_core_processes(),
        tun_enabled=bool(tun_item.get("EnableTun")),
        tun_adapter_status=get_tun_adapter_status(),
        system_proxy=get_system_proxy_status(),
        active_route=get_active_route_name(v2rayn_root),
    )


def write_runner(script_path: str, content: str) -> str:
    with open(script_path, "w", encoding="utf-8", newline="") as script_file:
        script_file.write(content)
    return script_path


def python_literal(value: str) -> str:
    return repr(value)


def powershell_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def get_pythonw_executable() -> str:
    pythonw_path = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pythonw_path if os.path.isfile(pythonw_path) else sys.executable


def create_control_runner(root: str, route: VpnRoute | None, enable: bool) -> str:
    action = "enable" if enable else "disable"
    python_script_path = os.path.join(tempfile.gettempdir(), f"holy_hub_vpn_{action}.py")
    log_path = os.path.join(tempfile.gettempdir(), f"holy_hub_vpn_{action}.log")
    exe_path = os.path.join(root, "v2rayN.exe")
    config_path = get_gui_config_path(root)
    db_path = get_gui_db_path(root)
    route_id = route.route_id if route else ""
    route_name = route.remarks if route else ""
    python_content = (
        "import json\n"
        "import os\n"
        "import shutil\n"
        "import sqlite3\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "import winreg\n"
        "\n"
        f"ROOT = {python_literal(root)}\n"
        f"EXE_PATH = {python_literal(exe_path)}\n"
        f"CONFIG_PATH = {python_literal(config_path)}\n"
        f"DB_PATH = {python_literal(db_path)}\n"
        f"LOG_PATH = {python_literal(log_path)}\n"
        f"ROUTE_ID = {python_literal(route_id)}\n"
        f"ROUTE_NAME = {python_literal(route_name)}\n"
        f"ENABLE = {repr(enable)}\n"
        "PROCESSES = ('v2rayN.exe', 'xray.exe', 'v2ray.exe', 'sing-box.exe', 'mihomo.exe', 'clash.exe')\n"
        "CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)\n"
        "\n"
        "log_file = open(LOG_PATH, 'a', encoding='utf-8')\n"
        "sys.stdout = log_file\n"
        "sys.stderr = log_file\n"
        "\n"
        "def log(message):\n"
        "    print(message)\n"
        "    log_file.flush()\n"
        "\n"
        "def backup(path):\n"
        "    if not os.path.isfile(path):\n"
        "        return\n"
        "    stamp = time.strftime('%Y%m%d-%H%M%S')\n"
        "    shutil.copy2(path, f'{path}.holyhub-{stamp}.bak')\n"
        "\n"
        "def stop_processes():\n"
        "    for process_name in PROCESSES:\n"
        "        subprocess.run(['taskkill', '/IM', process_name, '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)\n"
        "\n"
        "def clear_system_proxy():\n"
        "    internet_settings = r'Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings'\n"
        "    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, internet_settings, 0, winreg.KEY_SET_VALUE) as key:\n"
        "        winreg.SetValueEx(key, 'ProxyEnable', 0, winreg.REG_DWORD, 0)\n"
        "        winreg.SetValueEx(key, 'ProxyServer', 0, winreg.REG_SZ, '')\n"
        "        try:\n"
        "            winreg.DeleteValue(key, 'AutoConfigURL')\n"
        "        except OSError:\n"
        "            pass\n"
        "    subprocess.run(['netsh', 'winhttp', 'reset', 'proxy'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)\n"
        "\n"
        "def update_gui_config():\n"
        "    if not os.path.isfile(CONFIG_PATH):\n"
        "        log(f'Config not found: {CONFIG_PATH}')\n"
        "        return\n"
        "    backup(CONFIG_PATH)\n"
        "    with open(CONFIG_PATH, 'r', encoding='utf-8-sig') as config_file:\n"
        "        config = json.load(config_file)\n"
        "    config.setdefault('SystemProxyItem', {})['SysProxyType'] = 0\n"
        "    tun = config.setdefault('TunModeItem', {})\n"
        "    tun['EnableTun'] = bool(ENABLE)\n"
        "    if ENABLE:\n"
        "        tun['AutoRoute'] = True\n"
        "        tun['StrictRoute'] = True\n"
        "        tun.setdefault('Stack', 'gvisor')\n"
        "        routing = config.setdefault('RoutingBasicItem', {})\n"
        "        if ROUTE_ID:\n"
        "            routing['RoutingIndexId'] = ROUTE_ID\n"
        "    with open(CONFIG_PATH, 'w', encoding='utf-8', newline='') as config_file:\n"
        "        json.dump(config, config_file, ensure_ascii=False, indent=2)\n"
        "        config_file.write('\\n')\n"
        "\n"
        "def update_routing_db():\n"
        "    if not ENABLE or not ROUTE_ID or not os.path.isfile(DB_PATH):\n"
        "        return\n"
        "    backup(DB_PATH)\n"
        "    con = sqlite3.connect(DB_PATH)\n"
        "    try:\n"
        "        con.execute('update RoutingItem set IsActive = case when Id = ? then 1 else 0 end', (ROUTE_ID,))\n"
        "        con.execute('update RoutingItem set Enabled = 1 where Id = ?', (ROUTE_ID,))\n"
        "        con.commit()\n"
        "    finally:\n"
        "        con.close()\n"
        "\n"
        "log('Stopping V2rayN and cores...')\n"
        "stop_processes()\n"
        "time.sleep(0.8)\n"
        "log('Clearing system proxy...')\n"
        "clear_system_proxy()\n"
        "log('Updating V2rayN config...')\n"
        "update_gui_config()\n"
        "update_routing_db()\n"
        "if ENABLE:\n"
        "    if not os.path.isfile(EXE_PATH):\n"
        "        log(f'v2rayN.exe not found: {EXE_PATH}')\n"
        "        sys.exit(1)\n"
        "    log(f'Route: {ROUTE_NAME or ROUTE_ID or \"current\"}')\n"
        "    log('Starting V2rayN with TUN enabled...')\n"
        "    subprocess.Popen([EXE_PATH], cwd=ROOT, creationflags=CREATE_NO_WINDOW)\n"
        "else:\n"
        "    log('VPN disabled. V2rayN is stopped.')\n"
        "log('Done.')\n"
        "log_file.close()\n"
    )
    return write_runner(python_script_path, python_content)


def run_elevated_runner(script_path: str) -> None:
    pythonw_path = get_pythonw_executable()
    command = (
        "Start-Process "
        f"-FilePath {powershell_literal(pythonw_path)} "
        f"-ArgumentList {powershell_literal(script_path)} "
        "-Verb RunAs "
        "-WindowStyle Hidden"
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        shell=False,
        creationflags=CREATE_NO_WINDOW,
    )


def enable_vpn(route: VpnRoute | None, root: str | None = None) -> str:
    v2rayn_root = root or find_v2rayn_root()
    if not v2rayn_root:
        return "Папка V2rayN не найдена."
    selected_route = route or get_default_route(list_routes(v2rayn_root))
    runner = create_control_runner(v2rayn_root, selected_route, enable=True)
    run_elevated_runner(runner)
    route_text = selected_route.remarks if selected_route else "текущий профиль"
    return f"Открываю включение VPN: clear system proxy, {route_text}, Enable TUN. Подтвердите UAC."


def disable_vpn(root: str | None = None) -> str:
    v2rayn_root = root or find_v2rayn_root()
    if not v2rayn_root:
        return "Папка V2rayN не найдена."
    runner = create_control_runner(v2rayn_root, route=None, enable=False)
    run_elevated_runner(runner)
    return "Открываю отключение VPN: clear system proxy, TUN off, остановка V2rayN. Подтвердите UAC."


def start_v2rayn(root: str | None = None) -> str:
    v2rayn_root = root or find_v2rayn_root()
    exe_path = get_exe_path(v2rayn_root)
    if not v2rayn_root or not exe_path:
        return "v2rayN.exe не найден."
    subprocess.Popen([exe_path], cwd=v2rayn_root, shell=False, creationflags=CREATE_NO_WINDOW)
    return "Открываю V2rayN."
