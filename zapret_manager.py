from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass


DEFAULT_FOLDER_NAME = "8800"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class ZapretStrategy:
    index: int
    filename: str
    display_name: str
    path: str


@dataclass(frozen=True)
class ZapretStatus:
    root: str | None
    service_state: str
    windivert_state: str
    process_running: bool
    installed_strategy: str


def service_sort_key(text: str) -> str:
    return re.sub(r"(\d+)", lambda match: match.group(1).zfill(8), text).lower()


def find_zapret_root() -> str | None:
    home = os.path.expanduser("~")
    candidates = [
        os.path.join(home, "Desktop", DEFAULT_FOLDER_NAME),
        os.path.join(home, "Documents", DEFAULT_FOLDER_NAME),
        os.path.join(home, "Downloads", DEFAULT_FOLDER_NAME),
        os.path.join(os.getcwd(), DEFAULT_FOLDER_NAME),
    ]
    for candidate in candidates:
        service_path = os.path.join(candidate, "service.bat")
        if os.path.isfile(service_path):
            return os.path.abspath(candidate)
    return None


def list_strategies(root: str | None = None) -> list[ZapretStrategy]:
    zapret_root = root or find_zapret_root()
    if not zapret_root:
        return []

    files = [
        name
        for name in os.listdir(zapret_root)
        if name.lower().endswith(".bat") and not name.lower().startswith("service")
    ]
    files.sort(key=service_sort_key)
    return [
        ZapretStrategy(
            index=index,
            filename=name,
            display_name=os.path.splitext(name)[0],
            path=os.path.join(zapret_root, name),
        )
        for index, name in enumerate(files, start=1)
    ]


def get_default_strategy(strategies: list[ZapretStrategy]) -> ZapretStrategy | None:
    for strategy in strategies:
        if strategy.display_name.lower() == "general (alt10)":
            return strategy
    return strategies[0] if strategies else None


def run_command(args: list[str]) -> str:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return f"{completed.stdout}\n{completed.stderr}".strip()


def parse_service_state(output: str) -> str:
    match = re.search(r"STATE\s*:\s*\d+\s+([A-Z_]+)", output, flags=re.IGNORECASE)
    if match:
        return match.group(1).upper()
    if "does not exist" in output.lower() or "specified service" in output.lower():
        return "NOT_INSTALLED"
    return "UNKNOWN"


def get_status(root: str | None = None) -> ZapretStatus:
    zapret_root = root or find_zapret_root()
    service_output = run_command(["sc", "query", "zapret"])
    windivert_output = run_command(["sc", "query", "WinDivert"])
    task_output = run_command(["tasklist", "/FI", "IMAGENAME eq winws.exe"])
    reg_output = run_command(
        [
            "reg",
            "query",
            r"HKLM\System\CurrentControlSet\Services\zapret",
            "/v",
            "zapret-discord-youtube",
        ]
    )

    installed_strategy = ""
    for line in reg_output.splitlines():
        if "zapret-discord-youtube" in line:
            parts = line.split("REG_SZ", 1)
            if len(parts) == 2:
                installed_strategy = parts[1].strip()
            break

    return ZapretStatus(
        root=zapret_root,
        service_state=parse_service_state(service_output),
        windivert_state=parse_service_state(windivert_output),
        process_running="winws.exe" in task_output.lower(),
        installed_strategy=installed_strategy,
    )


def get_game_filter_values(root: str) -> tuple[str, str, str]:
    flag_path = os.path.join(root, "utils", "game_filter.enabled")
    if not os.path.isfile(flag_path):
        return "12", "12", "12"

    try:
        with open(flag_path, "r", encoding="utf-8", errors="replace") as flag_file:
            mode = flag_file.readline().strip().lower()
    except OSError:
        return "12", "12", "12"

    if mode == "all":
        return "1024-65535", "1024-65535", "1024-65535"
    if mode == "tcp":
        return "1024-65535", "1024-65535", "12"
    return "1024-65535", "12", "1024-65535"


def extract_strategy_args(strategy: ZapretStrategy, root: str) -> str:
    bin_path = os.path.join(root, "bin") + os.sep
    lists_path = os.path.join(root, "lists") + os.sep
    game_filter, game_filter_tcp, game_filter_udp = get_game_filter_values(root)

    try:
        with open(strategy.path, "r", encoding="utf-8", errors="replace") as strategy_file:
            lines = strategy_file.readlines()
    except OSError:
        return ""

    captured: list[str] = []
    capture = False
    for raw_line in lines:
        line = raw_line.strip()
        if not capture:
            marker = "%BIN%winws.exe"
            marker_index = line.lower().find(marker.lower())
            if marker_index < 0:
                continue
            capture = True
            after_marker = line[marker_index + len(marker):]
            if after_marker.startswith('"'):
                after_marker = after_marker[1:]
            line = after_marker.strip()

        continued = line.endswith("^")
        if continued:
            line = line[:-1].rstrip()
        if line:
            captured.append(line)
        if capture and not continued:
            break

    args = " ".join(captured)
    replacements = {
        "%BIN%": bin_path,
        "%LISTS%": lists_path,
        "%GameFilterTCP%": game_filter_tcp,
        "%GameFilterUDP%": game_filter_udp,
        "%GameFilter%": game_filter,
    }
    for old, new in replacements.items():
        args = args.replace(old, new)
    return re.sub(r"\s+", " ", args).strip()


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


def create_install_runner(root: str, strategy: ZapretStrategy) -> str:
    script_path = os.path.join(tempfile.gettempdir(), "holy_hub_zapret_install.cmd")
    python_script_path = os.path.join(tempfile.gettempdir(), "holy_hub_zapret_install.py")
    log_path = os.path.join(tempfile.gettempdir(), "holy_hub_zapret_install.log")
    exe_path = os.path.join(root, "bin", "winws.exe")
    args = extract_strategy_args(strategy, root)
    python_content = (
        "import ctypes\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "import winreg\n"
        "\n"
        "CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)\n"
        f"ROOT = {python_literal(root)}\n"
        f"EXE_PATH = {python_literal(exe_path)}\n"
        f"LOG_PATH = {python_literal(log_path)}\n"
        f"ARGS_TEXT = {python_literal(args)}\n"
        f"STRATEGY_NAME = {python_literal(strategy.display_name)}\n"
        "SERVICE_NAME = 'zapret'\n"
        "SERVICE_DISPLAY = 'zapret'\n"
        "DESCRIPTION = 'Zapret DPI bypass software'\n"
        "\n"
        "advapi32 = ctypes.WinDLL('advapi32', use_last_error=True)\n"
        "kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)\n"
        "SC_MANAGER_ALL_ACCESS = 0xF003F\n"
        "SERVICE_ALL_ACCESS = 0xF01FF\n"
        "SERVICE_WIN32_OWN_PROCESS = 0x00000010\n"
        "SERVICE_AUTO_START = 0x00000002\n"
        "SERVICE_ERROR_NORMAL = 0x00000001\n"
        "SERVICE_CONTROL_STOP = 0x00000001\n"
        "\n"
        "log_file = open(LOG_PATH, 'a', encoding='utf-8')\n"
        "sys.stdout = log_file\n"
        "sys.stderr = log_file\n"
        "\n"
        "advapi32.OpenSCManagerW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]\n"
        "advapi32.OpenSCManagerW.restype = ctypes.c_void_p\n"
        "advapi32.OpenServiceW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]\n"
        "advapi32.OpenServiceW.restype = ctypes.c_void_p\n"
        "advapi32.CreateServiceW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p]\n"
        "advapi32.CreateServiceW.restype = ctypes.c_void_p\n"
        "advapi32.StartServiceW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]\n"
        "advapi32.StartServiceW.restype = ctypes.c_int\n"
        "advapi32.DeleteService.argtypes = [ctypes.c_void_p]\n"
        "advapi32.DeleteService.restype = ctypes.c_int\n"
        "advapi32.ControlService.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]\n"
        "advapi32.ControlService.restype = ctypes.c_int\n"
        "advapi32.CloseServiceHandle.argtypes = [ctypes.c_void_p]\n"
        "advapi32.CloseServiceHandle.restype = ctypes.c_int\n"
        "\n"
        "def last_error_message():\n"
        "    code = ctypes.get_last_error()\n"
        "    return code, ctypes.FormatError(code)\n"
        "\n"
        "def fail(action):\n"
        "    code, message = last_error_message()\n"
        "    print(f'{action} failed: [{code}] {message}')\n"
        "    sys.exit(code or 1)\n"
        "\n"
        "print('Installing zapret service...')\n"
        "print(f'Strategy: {STRATEGY_NAME}')\n"
        "subprocess.run(['cmd', '/c', 'service.bat', 'load_user_lists'], cwd=ROOT, creationflags=CREATE_NO_WINDOW)\n"
        "subprocess.run(['netsh', 'interface', 'tcp', 'set', 'global', 'timestamps=enabled'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)\n"
        "subprocess.run(['taskkill', '/IM', 'winws.exe', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)\n"
        "\n"
        "scm = advapi32.OpenSCManagerW(None, None, SC_MANAGER_ALL_ACCESS)\n"
        "if not scm:\n"
        "    fail('OpenSCManagerW')\n"
        "\n"
        "existing = advapi32.OpenServiceW(scm, SERVICE_NAME, SERVICE_ALL_ACCESS)\n"
        "if existing:\n"
        "    status_buffer = ctypes.create_string_buffer(64)\n"
        "    advapi32.ControlService(existing, SERVICE_CONTROL_STOP, ctypes.byref(status_buffer))\n"
        "    time.sleep(0.5)\n"
        "    advapi32.DeleteService(existing)\n"
        "    advapi32.CloseServiceHandle(existing)\n"
        "    time.sleep(0.5)\n"
        "\n"
        "binary_path = f'\"{EXE_PATH}\" {ARGS_TEXT.strip()}'\n"
        "service = advapi32.CreateServiceW(\n"
        "    scm,\n"
        "    SERVICE_NAME,\n"
        "    SERVICE_DISPLAY,\n"
        "    SERVICE_ALL_ACCESS,\n"
        "    SERVICE_WIN32_OWN_PROCESS,\n"
        "    SERVICE_AUTO_START,\n"
        "    SERVICE_ERROR_NORMAL,\n"
        "    binary_path,\n"
        "    None,\n"
        "    None,\n"
        "    None,\n"
        "    None,\n"
        "    None,\n"
        ")\n"
        "if not service:\n"
        "    advapi32.CloseServiceHandle(scm)\n"
        "    fail('CreateServiceW')\n"
        "\n"
        "subprocess.run(['sc', 'description', SERVICE_NAME, DESCRIPTION], creationflags=CREATE_NO_WINDOW)\n"
        "if not advapi32.StartServiceW(service, 0, None):\n"
        "    code, message = last_error_message()\n"
        "    if code != 1056:\n"
        "        print(f'StartServiceW warning: [{code}] {message}')\n"
        "\n"
        "with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, r'System\\CurrentControlSet\\Services\\zapret', 0, winreg.KEY_SET_VALUE) as key:\n"
        "    winreg.SetValueEx(key, 'zapret-discord-youtube', 0, winreg.REG_SZ, STRATEGY_NAME)\n"
        "\n"
        "advapi32.CloseServiceHandle(service)\n"
        "advapi32.CloseServiceHandle(scm)\n"
        "print('Done.')\n"
    )
    write_runner(python_script_path, python_content)
    content = (
        "@echo off\r\n"
        "chcp 65001 > nul\r\n"
        f"\"{sys.executable}\" \"{python_script_path}\"\r\n"
        "echo.\r\n"
        "pause\r\n"
    )
    write_runner(script_path, content)
    return python_script_path


def create_remove_runner(root: str) -> str:
    script_path = os.path.join(tempfile.gettempdir(), "holy_hub_zapret_remove.cmd")
    python_script_path = os.path.join(tempfile.gettempdir(), "holy_hub_zapret_remove.py")
    log_path = os.path.join(tempfile.gettempdir(), "holy_hub_zapret_remove.log")
    python_content = (
        "import ctypes\n"
        "import subprocess\n"
        "import sys\n"
        "import time\n"
        "import winreg\n"
        "\n"
        "CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)\n"
        f"LOG_PATH = {python_literal(log_path)}\n"
        "SERVICES = ('zapret', 'WinDivert', 'WinDivert14')\n"
        "REGISTRY_PATH = r'System\\CurrentControlSet\\Services\\zapret'\n"
        "\n"
        "advapi32 = ctypes.WinDLL('advapi32', use_last_error=True)\n"
        "SC_MANAGER_ALL_ACCESS = 0xF003F\n"
        "SERVICE_ALL_ACCESS = 0xF01FF\n"
        "SERVICE_CONTROL_STOP = 0x00000001\n"
        "\n"
        "log_file = open(LOG_PATH, 'a', encoding='utf-8')\n"
        "sys.stdout = log_file\n"
        "sys.stderr = log_file\n"
        "\n"
        "advapi32.OpenSCManagerW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]\n"
        "advapi32.OpenSCManagerW.restype = ctypes.c_void_p\n"
        "advapi32.OpenServiceW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]\n"
        "advapi32.OpenServiceW.restype = ctypes.c_void_p\n"
        "advapi32.ControlService.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]\n"
        "advapi32.ControlService.restype = ctypes.c_int\n"
        "advapi32.DeleteService.argtypes = [ctypes.c_void_p]\n"
        "advapi32.DeleteService.restype = ctypes.c_int\n"
        "advapi32.CloseServiceHandle.argtypes = [ctypes.c_void_p]\n"
        "advapi32.CloseServiceHandle.restype = ctypes.c_int\n"
        "\n"
        "def last_error_message():\n"
        "    code = ctypes.get_last_error()\n"
        "    return code, ctypes.FormatError(code)\n"
        "\n"
        "def remove_service(scm, service_name):\n"
        "    service = advapi32.OpenServiceW(scm, service_name, SERVICE_ALL_ACCESS)\n"
        "    if not service:\n"
        "        code, _message = last_error_message()\n"
        "        if code in (1060, 2):\n"
        "            print(f'{service_name}: not installed')\n"
        "        else:\n"
        "            print(f'{service_name}: open warning [{code}] {ctypes.FormatError(code)}')\n"
        "        return\n"
        "\n"
        "    try:\n"
        "        print(f'{service_name}: stopping...')\n"
        "        status_buffer = ctypes.create_string_buffer(128)\n"
        "        advapi32.ControlService(service, SERVICE_CONTROL_STOP, ctypes.byref(status_buffer))\n"
        "        time.sleep(0.8)\n"
        "\n"
        "        print(f'{service_name}: deleting...')\n"
        "        if advapi32.DeleteService(service):\n"
        "            print(f'{service_name}: deleted')\n"
        "        else:\n"
        "            code, message = last_error_message()\n"
        "            if code == 1072:\n"
        "                print(f'{service_name}: already marked for deletion')\n"
        "            else:\n"
        "                print(f'{service_name}: delete warning [{code}] {message}')\n"
        "    finally:\n"
        "        advapi32.CloseServiceHandle(service)\n"
        "\n"
        "print('Removing zapret services...')\n"
        "subprocess.run(['taskkill', '/IM', 'winws.exe', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)\n"
        "\n"
        "scm = advapi32.OpenSCManagerW(None, None, SC_MANAGER_ALL_ACCESS)\n"
        "if not scm:\n"
        "    code, message = last_error_message()\n"
        "    print(f'OpenSCManagerW failed: [{code}] {message}')\n"
        "    sys.exit(code or 1)\n"
        "\n"
        "try:\n"
        "    for service_name in SERVICES:\n"
        "        remove_service(scm, service_name)\n"
        "finally:\n"
        "    advapi32.CloseServiceHandle(scm)\n"
        "\n"
        "try:\n"
        "    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, REGISTRY_PATH, 0, winreg.KEY_SET_VALUE) as key:\n"
        "        try:\n"
        "            winreg.DeleteValue(key, 'zapret-discord-youtube')\n"
        "        except OSError:\n"
        "            pass\n"
        "except OSError:\n"
        "    pass\n"
        "\n"
        "print('Done.')\n"
    )
    write_runner(python_script_path, python_content)
    content = (
        "@echo off\r\n"
        "chcp 65001 > nul\r\n"
        f"\"{sys.executable}\" \"{python_script_path}\"\r\n"
        "echo.\r\n"
        "pause\r\n"
    )
    write_runner(script_path, content)
    return python_script_path


def run_elevated_script(script_path: str) -> None:
    pythonw_path = get_pythonw_executable()
    command = (
        "Start-Process "
        f"-FilePath {powershell_literal(pythonw_path)} "
        f"-ArgumentList {powershell_literal(script_path)} "
        "-Verb RunAs "
        "-WindowStyle Hidden"
    )
    subprocess.Popen(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
        ],
        shell=False,
        creationflags=CREATE_NO_WINDOW,
    )


def install_strategy(strategy: ZapretStrategy, root: str | None = None) -> str:
    zapret_root = root or find_zapret_root()
    if not zapret_root:
        return "Папка 8800 с service.bat не найдена."
    runner = create_install_runner(zapret_root, strategy)
    run_elevated_script(runner)
    return f"Открываю установку стратегии: {strategy.display_name}. Подтвердите UAC."


def remove_services(root: str | None = None) -> str:
    zapret_root = root or find_zapret_root()
    if not zapret_root:
        return "Папка 8800 с service.bat не найдена."
    runner = create_remove_runner(zapret_root)
    run_elevated_script(runner)
    return "Открываю удаление служб zapret. Подтвердите UAC."
