import json
import math
import os
import queue
import secrets
import subprocess
import threading
import tkinter as tk
import time
import webbrowser
from array import array
from tkinter import filedialog, messagebox, ttk

import sounddevice as sd
from vosk import KaldiRecognizer, Model

from assistant import (
    AI_AGENT,
    BLOCK_SIZE,
    DEFAULT_AI_PROVIDER,
    DEFAULT_OPENAI_BASE_URL,
    DEFAULT_OPENAI_MODEL,
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    SAMPLE_RATE,
    WAKE_WORD,
    VoiceAssistant,
    contains_wake_word,
    extract_command_from_wake_phrase,
    find_model_path,
    handle_command,
    normalize,
    read_settings,
    write_settings,
)
from cloudflare_tunnel import CloudflareQuickTunnel
from github_mobile_link import GitHubMobileLink, create_or_update_mobile_link_gist, now_stamp
from hub import HubApp, create_default_registry
from mobile_music_server import MobileMusicServer
from music_player_manager import (
    ANALYSIS_LEVELS_PER_SECOND,
    MciMusicPlayer,
    MusicTrack,
    OnlineMusicResult,
    SEARCH_SOURCE_LABELS,
    analyze_audio_levels,
    default_music_roots,
    download_online_music,
    format_time,
    list_music_tracks,
    search_online_music,
    youtube_search_page_url,
)
from pc_profiles_manager import (
    SteamGame,
    WorkApp,
    close_everything_except_allowed,
    get_pc_load_status,
    get_work_apps,
    launch_steam_game,
    launch_work_app,
    launch_work_apps,
    list_steam_games,
)
from zapret_manager import (
    ZapretStrategy,
    find_zapret_root,
    get_default_strategy,
    get_status,
    install_strategy,
    list_strategies,
    remove_services,
)
from v2rayn_manager import (
    VpnRoute,
    disable_vpn,
    enable_vpn,
    find_v2rayn_root,
    get_default_route,
    get_status as get_vpn_status,
    list_routes,
    start_v2rayn,
)
from vps_music_relay import DEFAULT_RELAY_SECRET, DEFAULT_RELAY_SERVER_URL, VpsMusicRelayClient


MUSIC_TELEGRAM_BOT = "mus_vir_bot"
DEFAULT_THEME_ID = "graphite_ice_coral"
MUSIC_VISUALIZER_HEIGHT = 330
MUSIC_VISUALIZER_FRAME_MS = 16

THEMES = {
    "original_olive": {
        "label": "Старая тема",
        "description": "Тёплая зелёно-оливковая палитра, с которой хаб начинался.",
        "colors": {
            "bg": "#10120f",
            "panel": "#171b16",
            "panel_2": "#1e251d",
            "panel_3": "#273126",
            "line": "#3e4a3d",
            "line_hot": "#6a7460",
            "text": "#f5f2e8",
            "muted": "#c1c8b4",
            "dim": "#7f8876",
            "gold": "#d7bf73",
            "gold_2": "#f1dc9b",
            "crimson": "#b95b57",
            "crimson_hot": "#d97770",
            "green": "#658a55",
            "purple": "#8f7ab3",
            "danger": "#e06f69",
            "input": "#11150f",
            "chip": "#2d3929",
            "soft": "#202a20",
        },
    },
    "graphite_ice_coral": {
        "label": "Graphite + Ice + Coral",
        "description": "Графитовая база, холодный голубой акцент и мягкий коралл.",
        "colors": {
            "bg": "#0f1117",
            "panel": "#171a22",
            "panel_2": "#1c202a",
            "panel_3": "#222733",
            "line": "#333a49",
            "line_hot": "#56657a",
            "text": "#eef4fb",
            "muted": "#9aa7b8",
            "dim": "#6f7b8f",
            "gold": "#8ecae6",
            "gold_2": "#d9f3ff",
            "crimson": "#ff6b6b",
            "crimson_hot": "#ff8585",
            "green": "#6ee7b7",
            "purple": "#b8a4ff",
            "danger": "#ff6b6b",
            "input": "#10131a",
            "chip": "#263241",
            "soft": "#1d2430",
        },
    },
    "charcoal_mint_amber": {
        "label": "Charcoal + Mint + Amber",
        "description": "Спокойный угольный фон, мятный основной акцент и янтарь.",
        "colors": {
            "bg": "#101214",
            "panel": "#181c1f",
            "panel_2": "#1d2326",
            "panel_3": "#23292d",
            "line": "#354045",
            "line_hot": "#65736e",
            "text": "#edf2ef",
            "muted": "#9fb2aa",
            "dim": "#718078",
            "gold": "#f2c86b",
            "gold_2": "#ffe6a3",
            "crimson": "#2fae88",
            "crimson_hot": "#45c49d",
            "green": "#6ee7b7",
            "purple": "#8ecae6",
            "danger": "#f87171",
            "input": "#101416",
            "chip": "#24332f",
            "soft": "#20282b",
        },
    },
    "dark_neutral_soft_red": {
        "label": "Dark Neutral + Soft Red",
        "description": "Нейтральная тёмная тема с мягким красным акцентом.",
        "colors": {
            "bg": "#111111",
            "panel": "#1b1b1d",
            "panel_2": "#222224",
            "panel_3": "#29292c",
            "line": "#3d3d40",
            "line_hot": "#6b625c",
            "text": "#f2f0ed",
            "muted": "#aaa6a0",
            "dim": "#77716b",
            "gold": "#c9b18a",
            "gold_2": "#ead8b7",
            "crimson": "#d96459",
            "crimson_hot": "#ed7b70",
            "green": "#86a36a",
            "purple": "#a391bd",
            "danger": "#e06f69",
            "input": "#151518",
            "chip": "#312b2a",
            "soft": "#242426",
        },
    },
    "light_mode": {
        "label": "Light Mode",
        "description": "Светлый режим для дневной работы и читаемых настроек.",
        "colors": {
            "bg": "#f3f5f7",
            "panel": "#ffffff",
            "panel_2": "#f7f9fb",
            "panel_3": "#e8edf2",
            "line": "#cfd8e2",
            "line_hot": "#9facbb",
            "text": "#20242a",
            "muted": "#66717f",
            "dim": "#8792a0",
            "gold": "#2a9d8f",
            "gold_2": "#0f766e",
            "crimson": "#e85d75",
            "crimson_hot": "#f0788d",
            "green": "#2a9d8f",
            "purple": "#756bb1",
            "danger": "#d84f5f",
            "input": "#ffffff",
            "chip": "#dde6ee",
            "soft": "#edf2f7",
        },
    },
    "ink_mint_rose": {
        "label": "Ink Mint Rose",
        "description": "Чернильный тёмный фон, свежая мята и мягкий розовый акцент.",
        "colors": {
            "bg": "#101112",
            "panel": "#181a1b",
            "panel_2": "#1f2223",
            "panel_3": "#292d2f",
            "line": "#3c4547",
            "line_hot": "#5f7771",
            "text": "#f1f4f2",
            "muted": "#a5b3ae",
            "dim": "#74817d",
            "gold": "#7dd3c7",
            "gold_2": "#c9fff4",
            "crimson": "#e86f8f",
            "crimson_hot": "#f48aa4",
            "green": "#6fd199",
            "purple": "#b6a6d9",
            "danger": "#f36f6f",
            "input": "#111415",
            "chip": "#273633",
            "soft": "#222627",
        },
    },
    "carbon_lime": {
        "label": "Carbon Lime",
        "description": "Контрастная карбоновая тема с лаймовым светом и ягодным акцентом.",
        "colors": {
            "bg": "#0f1010",
            "panel": "#171918",
            "panel_2": "#1d211f",
            "panel_3": "#262b28",
            "line": "#3b433d",
            "line_hot": "#7a8c66",
            "text": "#f0f5ee",
            "muted": "#a6b1a0",
            "dim": "#77806f",
            "gold": "#b8e986",
            "gold_2": "#e1ffc2",
            "crimson": "#e05d8f",
            "crimson_hot": "#ef7aaa",
            "green": "#8fd66b",
            "purple": "#9ba7d6",
            "danger": "#ee6d6d",
            "input": "#111312",
            "chip": "#2d3826",
            "soft": "#222722",
        },
    },
    "porcelain_teal": {
        "label": "Porcelain Teal",
        "description": "Чистая светлая тема с бирюзой, графитом и спокойным кораллом.",
        "colors": {
            "bg": "#eef2f3",
            "panel": "#ffffff",
            "panel_2": "#f8fbfb",
            "panel_3": "#dde8e8",
            "line": "#c7d5d6",
            "line_hot": "#8aa4a6",
            "text": "#202828",
            "muted": "#5f7072",
            "dim": "#839193",
            "gold": "#1b9aaa",
            "gold_2": "#106a74",
            "crimson": "#d95f59",
            "crimson_hot": "#e97872",
            "green": "#2a9d8f",
            "purple": "#7b6ca8",
            "danger": "#cc4c56",
            "input": "#ffffff",
            "chip": "#dcebec",
            "soft": "#eaf1f2",
        },
    },
    "midnight_ruby": {
        "label": "Midnight Ruby",
        "description": "Глубокий нейтральный тёмный режим с рубином и холодным металлом.",
        "colors": {
            "bg": "#100f10",
            "panel": "#191719",
            "panel_2": "#211f21",
            "panel_3": "#2d292d",
            "line": "#433a40",
            "line_hot": "#755964",
            "text": "#f4f0f2",
            "muted": "#b0a4aa",
            "dim": "#7e7379",
            "gold": "#9ccfd8",
            "gold_2": "#d3f5fa",
            "crimson": "#c94f6d",
            "crimson_hot": "#df6a86",
            "green": "#75b889",
            "purple": "#b59ad6",
            "danger": "#ee6b77",
            "input": "#141214",
            "chip": "#33262c",
            "soft": "#282428",
        },
    },
    "paper_sakura": {
        "label": "Paper Sakura",
        "description": "Мягкая светлая палитра с серой бумагой, сакурой и зелёным балансом.",
        "colors": {
            "bg": "#f1f2f4",
            "panel": "#ffffff",
            "panel_2": "#f7f7f8",
            "panel_3": "#e8e9ec",
            "line": "#d3d6dc",
            "line_hot": "#a8adb8",
            "text": "#26272b",
            "muted": "#686d77",
            "dim": "#8b909a",
            "gold": "#3f9f8f",
            "gold_2": "#24776b",
            "crimson": "#d96c8a",
            "crimson_hot": "#e986a0",
            "green": "#438f72",
            "purple": "#7f6fb0",
            "danger": "#cf5965",
            "input": "#ffffff",
            "chip": "#e7edf0",
            "soft": "#edf0f3",
        },
    },
    "terminal_glow": {
        "label": "Terminal Glow",
        "description": "Современный терминальный стиль: тёмная база, зелёное свечение и янтарная деталь.",
        "colors": {
            "bg": "#0d100e",
            "panel": "#151a16",
            "panel_2": "#1b221d",
            "panel_3": "#243026",
            "line": "#354438",
            "line_hot": "#66825c",
            "text": "#edf5ef",
            "muted": "#a2b3a4",
            "dim": "#728076",
            "gold": "#f0c95a",
            "gold_2": "#ffe8a3",
            "crimson": "#63c27a",
            "crimson_hot": "#7bd990",
            "green": "#63c27a",
            "purple": "#8fb1d9",
            "danger": "#e06a65",
            "input": "#0f1411",
            "chip": "#263523",
            "soft": "#202820",
        },
    },
}

FRIDAY_COMMAND_GROUPS = (
    (
        "Активация и остановка",
        (
            "пятница",
            "пятница, <команда>",
            "выход / стоп / пока / завершить",
        ),
    ),
    (
        "Быстрая информация",
        (
            "время",
            "дата",
            "число",
        ),
    ),
    (
        "Сайты и стандартные приложения",
        (
            "открой ютуб / открой youtube",
            "открой гугл / открой google",
            "открой браузер",
            "открой блокнот",
        ),
    ),
    (
        "Приложения, игры и протоколы",
        (
            "открой <название>",
            "запусти <название>",
            "открой приложение <название>",
            "запусти приложение <название>",
            "открой программу <название>",
            "запусти программу <название>",
            "открой игру <название>",
            "запусти игру <название>",
            "открой телеграм / telegram / тг / тереграм",
            "открой дискорд / discord / дискомфорт",
        ),
    ),
    (
        "Файлы и папки",
        (
            "прочитай файл <название>",
            "прочитай документ <название>",
            "покажи содержимое файла <название>",
            "что в файле <название>",
            "объясни файл <название>",
            "проанализируй файл <название>",
            "суммируй файл <название>",
            "перескажи файл <название>",
            "разбери файл <название>",
            "открой файл <название>",
            "открой документ <название>",
            "запусти файл <название>",
            "покажи файл <название>",
            "открой папку <название>",
            "открой каталог <название>",
            "открой директорию <название>",
            "открой проект / открой папку проекта",
        ),
    ),
    (
        "Поиск",
        (
            "найди <запрос>",
            "найди файл <название>",
            "найди документ <название>",
            "где файл <название>",
            "где находится файл <название>",
        ),
    ),
    (
        "Безопасные команды PowerShell",
        (
            "выполни команду dir",
            "выполни whoami",
            "выполни ipconfig",
            "выполни tasklist",
            "выполни systeminfo",
            "выполни get-date",
        ),
    ),
    (
        "ИИ-ответ",
        (
            "любой другой вопрос или просьба уходит в выбранный ИИ-провайдер",
        ),
    ),
)


class HubGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("holy hub")
        self.configure_main_window()
        self.registry = create_default_registry()
        self.active_app_id = "hub"
        self.nav_buttons: dict[str, tk.Button] = {}
        self.app_frames: dict[str, tk.Frame] = {}
        self.dashboard_cards: list[tk.Frame] = []
        self.icon_images: list[tk.PhotoImage] = []
        self.zapret_root = find_zapret_root()
        self.zapret_strategies: list[ZapretStrategy] = []
        self.zapret_strategy_map: dict[str, ZapretStrategy] = {}
        self.vpn_root = find_v2rayn_root()
        self.vpn_routes: list[VpnRoute] = []
        self.vpn_route_map: dict[str, VpnRoute] = {}
        self.steam_games: list[SteamGame] = []
        self.work_apps: list[WorkApp] = []
        self.music_tracks: list[MusicTrack] = []
        self.music_track_cards: list[tk.Frame] = []
        self.music_selected_index: int | None = None
        self.online_music_results: list[OnlineMusicResult] = []
        self.music_player = MciMusicPlayer()
        self.music_current_index: int | None = None
        self.music_update_after_id: str | None = None
        self.music_visualizer_after_id: str | None = None
        self.music_visualizer_step = 0
        self.music_visualizer_dragging = False
        self.music_visualizer_pointer: tuple[float, float] | None = None
        self.music_visualizer_remote_dragging = False
        self.music_visualizer_remote_pointer: tuple[float, float] | None = None
        self.music_visualizer_ripples: list[dict[str, float]] = []
        self.music_visualizer_last_ripple_at = 0.0
        self.music_visualizer_remote_last_ripple_at = 0.0
        self.music_visualizer_width = 1
        self.music_visualizer_height = 1
        self.mobile_music_server: MobileMusicServer | None = None
        self.music_volume_value = 75
        self.music_levels: list[float] = []
        self.music_levels_path = ""
        self.music_levels_loading = False
        self.music_output_devices: dict[str, int | None] = {}
        self.music_output_device_buttons: dict[str, tk.Button] = {}
        self.music_output_device_label_value = "Наушники"
        self.music_output_device_var = tk.StringVar(value="Наушники")
        hub_settings = read_settings()
        self.github_mobile_token_var = tk.StringVar(value=str(hub_settings.get("github_mobile_token", "")))
        self.github_mobile_gist_var = tk.StringVar(value=str(hub_settings.get("github_mobile_gist_id", "")))
        self.github_mobile_raw_var = tk.StringVar(value=str(hub_settings.get("github_mobile_raw_url", "")))
        self.github_mobile_url_var = tk.StringVar(value=str(hub_settings.get("github_mobile_url", "")))
        self.github_mobile_status_var = tk.StringVar(value="GitHub Gist ещё не настроен.")
        self.cloudflare_tunnel = CloudflareQuickTunnel()
        self.cloudflare_mobile_status_var = tk.StringVar(value="Cloudflare: выключен.")
        self.vps_relay_url_var = tk.StringVar(value=str(hub_settings.get("vps_relay_url", DEFAULT_RELAY_SERVER_URL)))
        self.vps_relay_secret = str(hub_settings.get("vps_relay_secret", DEFAULT_RELAY_SECRET)) or secrets.token_urlsafe(24)
        self.vps_relay_status_var = tk.StringVar(value="VPS: выключен.")
        self.vps_music_relay: VpsMusicRelayClient | None = None
        self.profiles_load_after_id: str | None = None
        self.profiles_load_refreshing = False
        self.app_closing = False
        self.resize_after_id: str | None = None
        self.custom_window_maximized = False
        self.normal_window_geometry = ""
        self.window_drag_start: tuple[int, int, int, int] | None = None
        self.window_resize_start: tuple[int, int, int, int] | None = None
        self.online_music_source_labels = {"telegram_bot": "Telegram bot", **SEARCH_SOURCE_LABELS}
        self.online_music_source_by_label = {label: key for key, label in self.online_music_source_labels.items()}
        self.online_music_source_var = tk.StringVar(value=self.online_music_source_labels["telegram_bot"])
        self.music_seek_var = tk.IntVar(value=0)
        self.music_is_seeking = False
        self.theme_id = self.get_saved_theme_id()
        self.colors = self.get_theme_colors(self.theme_id)
        self.root.configure(bg=self.colors["bg"])
        self.set_window_icon()

        self.configure_styles()

        self.titlebar = self.create_window_chrome(root)
        self.titlebar.pack(fill=tk.X, padx=16, pady=(12, 0))

        self.shell = tk.Frame(root, bg=self.colors["bg"])
        self.shell.pack(fill=tk.BOTH, expand=True, padx=16, pady=(10, 8))
        self.shell.grid_rowconfigure(0, weight=1)
        self.shell.grid_columnconfigure(1, weight=1)

        self.resize_grip = tk.Frame(root, bg=self.colors["gold"], width=18, height=18, cursor="size_nw_se")
        self.resize_grip.pack(anchor="se", padx=16, pady=(0, 8))
        self.resize_grip.pack_propagate(False)
        self.resize_grip.bind("<ButtonPress-1>", self.start_window_resize)
        self.resize_grip.bind("<B1-Motion>", self.resize_window)

        self.sidebar = tk.Frame(
            self.shell,
            width=268,
            bg=self.colors["panel"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        self.sidebar.grid(row=0, column=0, sticky="nsw", padx=(0, 16))
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)

        self.brand_mark = tk.Label(
            self.sidebar,
            text="HH",
            fg=self.colors["panel"],
            bg=self.colors["gold_2"],
            padx=12,
            pady=7,
            font=("Segoe UI", 13, "bold"),
        )
        self.brand_mark.grid(row=0, column=0, sticky="w", padx=20, pady=(20, 0))

        self.brand_title = tk.Label(
            self.sidebar,
            text="Holy Hub",
            fg=self.colors["text"],
            bg=self.colors["panel"],
            justify=tk.LEFT,
            font=("Segoe UI", 20, "bold"),
        )
        self.brand_title.grid(row=1, column=0, sticky="w", padx=20, pady=(10, 0))

        self.subtitle = tk.Label(
            self.sidebar,
            text="Единый хаб приложений",
            fg=self.colors["muted"],
            bg=self.colors["panel"],
            font=("Segoe UI", 10),
        )
        self.subtitle.grid(row=2, column=0, sticky="w", padx=20, pady=(6, 16))

        self.status_chip = tk.Label(
            self.sidebar,
            text="ХАБ",
            fg=self.colors["text"],
            bg=self.colors["chip"],
            padx=14,
            pady=8,
            font=("Segoe UI", 9, "bold"),
        )
        self.status_chip.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 10))

        self.status_label = tk.Label(
            self.sidebar,
            text="Выберите приложение",
            anchor="w",
            fg=self.colors["muted"],
            bg=self.colors["panel"],
            wraplength=200,
            justify=tk.LEFT,
            font=("Segoe UI", 10),
        )
        self.status_label.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 16))

        self.profile_label = tk.Label(
            self.sidebar,
            text="ПРОФИЛИ ПК",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        self.profile_label.grid(row=5, column=0, sticky="w", padx=20, pady=(0, 8))

        self.profile_frame = tk.Frame(self.sidebar, bg=self.colors["panel"])
        self.profile_frame.grid(row=6, column=0, sticky="ew", padx=20, pady=(0, 16))
        self.profile_frame.grid_columnconfigure(0, weight=1)
        self.profile_frame.grid_columnconfigure(1, weight=1)

        self.profile_open_button = tk.Button(
            self.profile_frame,
            text="Панель",
            anchor="center",
            command=lambda: self.show_app("profiles"),
            bg=self.colors["soft"],
            fg=self.colors["text"],
            activebackground=self.colors["crimson"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.profile_open_button.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))

        self.profile_game_button = tk.Button(
            self.profile_frame,
            text="Игры",
            command=self.apply_game_profile,
            bg=self.colors["crimson"],
            fg=self.colors["text"],
            activebackground=self.colors["crimson"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            padx=8,
            pady=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.profile_game_button.grid(row=1, column=0, sticky="ew", padx=(0, 4))

        self.profile_work_button = tk.Button(
            self.profile_frame,
            text="Работа",
            command=self.apply_work_profile,
            bg=self.colors["soft"],
            fg=self.colors["text"],
            activebackground=self.colors["crimson"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            padx=8,
            pady=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.profile_work_button.grid(row=1, column=1, sticky="ew", padx=(4, 0))

        self.network_label = tk.Label(
            self.sidebar,
            text="СЕТЬ",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        self.network_label.grid(row=7, column=0, sticky="w", padx=20, pady=(0, 8))

        self.network_frame = tk.Frame(self.sidebar, bg=self.colors["panel"])
        self.network_frame.grid(row=8, column=0, sticky="ew", padx=20, pady=(0, 16))
        self.network_frame.grid_columnconfigure(0, weight=1)
        self.network_frame.grid_columnconfigure(1, weight=1)

        self.zapret_open_button = tk.Button(
            self.network_frame,
            text="Zapret",
            command=lambda: self.show_app("zapret"),
            bg=self.colors["soft"],
            fg=self.colors["text"],
            activebackground=self.colors["crimson"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            padx=8,
            pady=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.zapret_open_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))

        self.vpn_open_button = tk.Button(
            self.network_frame,
            text="VPN",
            command=lambda: self.show_app("vpn"),
            bg=self.colors["soft"],
            fg=self.colors["text"],
            activebackground=self.colors["crimson"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            padx=8,
            pady=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.vpn_open_button.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        self.nav_label = tk.Label(
            self.sidebar,
            text="ПРИЛОЖЕНИЯ",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        self.nav_label.grid(row=9, column=0, sticky="w", padx=20, pady=(0, 8))

        self.nav_frame = tk.Frame(self.sidebar, bg=self.colors["panel"])
        self.nav_frame.grid(row=10, column=0, sticky="ew", padx=20, pady=(0, 16))
        self.nav_frame.grid_columnconfigure(0, weight=1)
        self.create_nav_button("hub", "Главная", 0)
        for index, app in enumerate(self.registry.all(), start=1):
            self.create_nav_button(app.app_id, app.title, index)

        self.quick_label = tk.Label(
            self.sidebar,
            text="БЫСТРЫЙ ЗАПУСК",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        self.quick_label.grid(row=11, column=0, sticky="w", padx=20, pady=(0, 8))

        self.controls = tk.Frame(self.sidebar, bg=self.colors["panel"])
        self.controls.grid(row=12, column=0, sticky="ew", padx=20)
        self.controls.grid_columnconfigure(0, weight=1)

        self.start_button = ttk.Button(self.controls, text="▶  Старт", style="Accent.TButton", command=self.start_listening)
        self.start_button.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self.stop_button = ttk.Button(
            self.controls,
            text="■  Стоп",
            style="Ghost.TButton",
            command=self.stop_listening,
            state=tk.DISABLED,
        )
        self.stop_button.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        self.settings_button = ttk.Button(
            self.controls,
            text="⚙  Настройки",
            style="Settings.TButton",
            command=self.open_settings_window,
        )
        self.settings_button.grid(row=2, column=0, sticky="ew")

        self.ornament = tk.Label(
            self.sidebar,
            text="BUILD · SWITCH · RELAX",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        self.ornament.grid(row=14, column=0, sticky="sw", padx=20, pady=(0, 16))
        self.sidebar.grid_rowconfigure(13, weight=1)

        main = tk.Frame(self.shell, bg=self.colors["bg"])
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        header = tk.Frame(main, bg=self.colors["bg"])
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.grid_columnconfigure(0, weight=1)

        self.header_kicker = tk.Label(
            header,
            text="Локальный рабочий центр",
            fg=self.colors["gold"],
            bg=self.colors["bg"],
            font=("Segoe UI", 9, "bold"),
        )
        self.header_kicker.grid(row=0, column=0, sticky="w")

        self.header_title = tk.Label(
            header,
            text="Главная",
            fg=self.colors["text"],
            bg=self.colors["bg"],
            font=("Segoe UI", 28, "bold"),
        )
        self.header_title.grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.header_hint = tk.Label(
            header,
            text="Выберите приложение или добавьте новое через реестр хаба",
            fg=self.colors["muted"],
            bg=self.colors["bg"],
            font=("Segoe UI", 10),
        )
        self.header_hint.grid(row=2, column=0, sticky="w", pady=(4, 0))

        self.header_badge = tk.Label(
            header,
            text="CREATOR: HOLY MOLY",
            fg=self.colors["panel"],
            bg=self.colors["gold_2"],
            padx=16,
            pady=9,
            font=("Segoe UI", 9, "bold"),
        )
        self.header_badge.grid(row=0, column=1, rowspan=3, sticky="e")

        self.content = tk.Frame(main, bg=self.colors["bg"])
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.thinking_banner = tk.Label(
            self.content,
            text="Думаю...",
            fg=self.colors["text"],
            bg=self.colors["crimson"],
            padx=18,
            pady=10,
            font=("Segoe UI", 10, "bold"),
        )

        self.dashboard_frame = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        self.dashboard_frame.grid(row=0, column=0, sticky="nsew")
        self.build_dashboard(self.dashboard_frame)

        panel = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_rowconfigure(1, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        log_header = tk.Frame(panel, bg=self.colors["panel_2"])
        log_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        log_header.grid_columnconfigure(0, weight=1)

        log_title = tk.Label(
            log_header,
            text="Журнал диалога",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 13, "bold"),
        )
        log_title.grid(row=0, column=0, sticky="w")

        log_hint = tk.Label(
            log_header,
            text="VOSK · COMMAND ROUTER · AI AGENT",
            fg=self.colors["dim"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 9, "bold"),
        )
        log_hint.grid(row=0, column=1, sticky="e")

        log_frame = tk.Frame(panel, bg=self.colors["panel_3"], highlightbackground=self.colors["line_hot"], highlightthickness=1)
        log_frame.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 12))
        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        self.log = tk.Text(
            log_frame,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Consolas", 11),
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["gold_2"],
            relief=tk.FLAT,
            padx=14,
            pady=14,
            bd=0,
        )
        self.log.grid(row=0, column=0, sticky="nsew")

        self.log.tag_config("system", foreground=self.colors["muted"])
        self.log.tag_config("user", foreground=self.colors["gold"])
        self.log.tag_config("assistant", foreground=self.colors["text"])
        self.log.tag_config("error", foreground=self.colors["danger"])
        self.log.tag_config("audio", foreground=self.colors["purple"])

        command_row = tk.Frame(panel, bg=self.colors["panel_2"])
        command_row.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 14))
        command_row.grid_columnconfigure(0, weight=1)

        entry_shell = tk.Frame(command_row, bg=self.colors["input"], highlightbackground=self.colors["line"], highlightthickness=1)
        entry_shell.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        entry_shell.grid_columnconfigure(0, weight=1)

        self.command_entry = tk.Entry(
            entry_shell,
            font=("Segoe UI", 11),
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["gold_2"],
            relief=tk.FLAT,
            bd=0,
        )
        self.command_entry.grid(row=0, column=0, sticky="ew", ipady=11, padx=12)
        self.command_entry.bind("<Return>", self.on_manual_command)

        self.send_button = ttk.Button(command_row, text="Выполнить", style="Accent.TButton", command=self.on_manual_command)
        self.send_button.grid(row=0, column=1, sticky="e")

        self.footer = tk.Label(
            panel,
            text="Holy Hub · локальный центр управления · интерфейс comfort build",
            fg=self.colors["dim"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 9),
        )
        self.footer.grid(row=3, column=0, sticky="w", padx=18, pady=(0, 12))

        self.running = False
        self.worker_thread: threading.Thread | None = None

        self.assistant = VoiceAssistant(on_say=self.on_assistant_say)
        self.model = None
        self.recognizer = None
        self.microphone_device_id = self.get_saved_microphone_device_id()
        self.active_command_count = 0
        self.thinking_after_id: str | None = None
        self.thinking_animation_id: str | None = None
        self.thinking_message = "Думаю"
        self.thinking_step = 0
        self.last_audio_level_at = 0.0
        self.last_partial_phrase = ""
        self.last_partial_at = 0.0
        self.compact_mode = False
        self.awaiting_command = False
        self.app_frames = {
            "hub": self.dashboard_frame,
            "assistant": panel,
        }
        self.app_frames["profiles"] = self.create_profiles_frame()
        self.app_frames["zapret"] = self.create_zapret_frame()
        self.app_frames["vpn"] = self.create_vpn_frame()
        self.app_frames["music"] = self.create_music_frame()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.bind("<Configure>", self.on_window_resize)
        self.write_log("Система", "Интерфейс готов. Скажите 'пятница', чтобы дать команду.")
        self.show_app("hub")

    def configure_main_window(self) -> None:
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(max(1540, int(screen_width * 0.78)), max(1280, screen_width - 180))
        height = min(max(940, int(screen_height * 0.78)), max(780, screen_height - 140))
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(1280, 780)
        try:
            self.root.overrideredirect(False)
            self.root.resizable(True, True)
        except tk.TclError:
            pass

    def set_window_icon(self) -> None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        ico_path = os.path.join(base_dir, "assets", "holyhub.ico")
        png_path = os.path.join(base_dir, "assets", "holyhub-icon.png")
        titlebar_path = os.path.join(base_dir, "assets", "holyhub-titlebar.png")
        try:
            if os.path.isfile(ico_path):
                self.root.iconbitmap(ico_path)
        except tk.TclError:
            pass
        self.window_icon_image = None
        if os.path.isfile(titlebar_path):
            try:
                self.window_icon_image = tk.PhotoImage(file=titlebar_path)
            except tk.TclError:
                self.window_icon_image = None
        elif os.path.isfile(png_path):
            try:
                source = tk.PhotoImage(file=png_path)
                self.window_icon_image = source.subsample(max(1, source.width() // 28), max(1, source.height() // 28))
            except tk.TclError:
                self.window_icon_image = None

    def create_window_chrome(self, parent: tk.Tk) -> tk.Frame:
        bar = tk.Frame(parent, bg=self.colors["panel"], highlightbackground=self.colors["line"], highlightthickness=1)
        bar.grid_columnconfigure(1, weight=1)

        icon = tk.Label(bar, bg=self.colors["panel"])
        if self.window_icon_image:
            icon.config(image=self.window_icon_image)
        else:
            icon.config(text="HH", fg=self.colors["gold"], font=("Segoe UI", 10, "bold"))
        icon.grid(row=0, column=0, sticky="w", padx=(12, 8), pady=8)

        title = tk.Label(
            bar,
            text="holy hub",
            fg=self.colors["text"],
            bg=self.colors["panel"],
            font=("Segoe UI", 10, "bold"),
        )
        title.grid(row=0, column=1, sticky="w", pady=8)

        subtitle = tk.Label(
            bar,
            text="локальный центр управления",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 8, "bold"),
        )
        subtitle.grid(row=0, column=2, sticky="e", padx=(0, 12), pady=8)

        controls = tk.Frame(bar, bg=self.colors["panel"])
        controls.grid(row=0, column=3, sticky="e", padx=(0, 8))
        for column in range(3):
            controls.grid_columnconfigure(column, minsize=34)

        self.create_window_button(controls, "–", self.minimize_window).grid(row=0, column=0, padx=2)
        self.create_window_button(controls, "□", self.toggle_maximize_window).grid(row=0, column=1, padx=2)
        self.create_window_button(controls, "×", self.on_close, danger=True).grid(row=0, column=2, padx=2)

        for widget in (bar, icon, title, subtitle):
            widget.bind("<ButtonPress-1>", self.start_window_drag)
            widget.bind("<B1-Motion>", self.drag_window)
            widget.bind("<Double-Button-1>", lambda _event: self.toggle_maximize_window())
        return bar

    def create_window_button(self, parent: tk.Widget, text: str, command, danger: bool = False) -> tk.Button:  # type: ignore[no-untyped-def]
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=self.colors["danger"] if danger else self.colors["soft"],
            fg=self.colors["text"] if danger else self.colors["muted"],
            activebackground=self.colors["crimson_hot"] if danger else self.colors["panel_3"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            width=3,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )

    def start_window_drag(self, event) -> None:  # type: ignore[no-untyped-def]
        if self.custom_window_maximized:
            return
        self.window_drag_start = (event.x_root, event.y_root, self.root.winfo_x(), self.root.winfo_y())

    def drag_window(self, event) -> None:  # type: ignore[no-untyped-def]
        if not self.window_drag_start or self.custom_window_maximized:
            return
        start_x, start_y, window_x, window_y = self.window_drag_start
        self.root.geometry(f"+{window_x + event.x_root - start_x}+{window_y + event.y_root - start_y}")

    def start_window_resize(self, event) -> None:  # type: ignore[no-untyped-def]
        if self.custom_window_maximized:
            return
        self.window_resize_start = (event.x_root, event.y_root, self.root.winfo_width(), self.root.winfo_height())

    def resize_window(self, event) -> None:  # type: ignore[no-untyped-def]
        if not self.window_resize_start or self.custom_window_maximized:
            return
        start_x, start_y, width, height = self.window_resize_start
        new_width = max(1280, width + event.x_root - start_x)
        new_height = max(780, height + event.y_root - start_y)
        self.root.geometry(f"{new_width}x{new_height}")

    def minimize_window(self) -> None:
        try:
            self.root.iconify()
        except tk.TclError:
            self.root.iconify()

    def toggle_maximize_window(self) -> None:
        if self.custom_window_maximized:
            if self.normal_window_geometry:
                self.root.geometry(self.normal_window_geometry)
            self.custom_window_maximized = False
            return
        self.normal_window_geometry = self.root.geometry()
        width = self.root.winfo_screenwidth()
        height = self.root.winfo_screenheight()
        self.root.geometry(f"{width}x{height}+0+0")
        self.custom_window_maximized = True

    def create_scrollable_area(self, parent: tk.Widget, bg: str) -> tuple[tk.Canvas, tk.Frame]:
        canvas = tk.Canvas(parent, bg=bg, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=canvas.yview)
        content = tk.Frame(canvas, bg=bg)
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        def update_scroll_region(_event=None) -> None:  # type: ignore[no-untyped-def]
            canvas.configure(scrollregion=canvas.bbox("all"))

        def fit_content_width(event) -> None:  # type: ignore[no-untyped-def]
            canvas.itemconfigure(window_id, width=event.width)

        def on_mousewheel(event) -> None:  # type: ignore[no-untyped-def]
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def bind_mousewheel(_event=None) -> None:  # type: ignore[no-untyped-def]
            canvas.bind_all("<MouseWheel>", on_mousewheel)

        def unbind_mousewheel(_event=None) -> None:  # type: ignore[no-untyped-def]
            canvas.unbind_all("<MouseWheel>")

        content.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", fit_content_width)
        canvas.bind("<Enter>", bind_mousewheel)
        canvas.bind("<Leave>", unbind_mousewheel)

        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        return canvas, content

    def create_section_title(self, parent: tk.Widget, text: str, row: int) -> tk.Label:
        label = tk.Label(
            parent,
            text=text,
            fg=self.colors["text"],
            bg=self.colors["panel"],
            font=("Segoe UI", 13, "bold"),
        )
        label.grid(row=row, column=0, columnspan=2, sticky="w", pady=(16, 10))
        return label

    def get_saved_theme_id(self) -> str:
        theme_id = str(read_settings().get("theme_id", DEFAULT_THEME_ID))
        if theme_id not in THEMES:
            return DEFAULT_THEME_ID
        return theme_id

    def get_theme_colors(self, theme_id: str) -> dict[str, str]:
        theme = THEMES.get(theme_id, THEMES[DEFAULT_THEME_ID])
        return dict(theme["colors"])

    def save_theme_id(self, theme_id: str) -> None:
        if theme_id not in THEMES:
            theme_id = DEFAULT_THEME_ID
        settings = read_settings()
        settings["theme_id"] = theme_id
        write_settings(settings)
        self.theme_id = theme_id

    def normalize_theme_color(self, value: str) -> str:
        if not isinstance(value, str) or not value:
            return ""
        try:
            red, green, blue = self.root.winfo_rgb(value)
        except tk.TclError:
            return value.lower()
        return f"#{red // 256:02x}{green // 256:02x}{blue // 256:02x}"

    def retheme_widget_tree(self, widget: tk.Widget, old_colors: dict[str, str]) -> None:
        color_map = {
            self.normalize_theme_color(old_value): self.colors[key]
            for key, old_value in old_colors.items()
            if key in self.colors
        }
        options = (
            "background",
            "foreground",
            "activebackground",
            "activeforeground",
            "disabledbackground",
            "disabledforeground",
            "insertbackground",
            "selectbackground",
            "selectforeground",
            "highlightbackground",
            "highlightcolor",
            "troughcolor",
        )

        for option in options:
            try:
                current = widget.cget(option)
            except (tk.TclError, AttributeError):
                continue
            replacement = color_map.get(self.normalize_theme_color(str(current)))
            if replacement:
                try:
                    widget.configure(**{option: replacement})
                except tk.TclError:
                    pass

        if isinstance(widget, tk.Text):
            widget.tag_config("system", foreground=self.colors["muted"])
            widget.tag_config("user", foreground=self.colors["gold"])
            widget.tag_config("assistant", foreground=self.colors["text"])
            widget.tag_config("error", foreground=self.colors["danger"])
            widget.tag_config("audio", foreground=self.colors["purple"])

        for child in widget.winfo_children():
            self.retheme_widget_tree(child, old_colors)

    def apply_theme(self, theme_id: str, persist: bool = True) -> None:
        if theme_id not in THEMES:
            theme_id = DEFAULT_THEME_ID
        if theme_id == self.theme_id:
            return

        old_colors = self.colors
        self.theme_id = theme_id
        self.colors = self.get_theme_colors(theme_id)
        if persist:
            self.save_theme_id(theme_id)

        self.configure_styles()
        self.retheme_widget_tree(self.root, old_colors)
        self.root.configure(bg=self.colors["bg"])
        self.refresh_nav_buttons()
        self.update_header_for_app(self.active_app_id)

        if self.running:
            self.status_chip.config(text="СЛУШАЮ", bg=self.colors["green"])

        try:
            self.render_music_output_device_buttons()
            self.draw_music_timeline()
            self.draw_music_volume()
            self.update_music_visualizer()
        except (tk.TclError, AttributeError):
            pass

        self.root.update_idletasks()

    def get_saved_microphone_device_id(self) -> int | None:
        value = read_settings().get("microphone_device_id")
        if value in (None, "", "default"):
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def save_microphone_device_id(self, device_id: int | None) -> None:
        settings = read_settings()
        if device_id is None:
            settings.pop("microphone_device_id", None)
        else:
            settings["microphone_device_id"] = device_id
        write_settings(settings)
        self.microphone_device_id = device_id

    def get_microphone_options(self) -> list[tuple[str, int | None]]:
        options: list[tuple[str, int | None]] = [("Системный микрофон", None)]
        try:
            devices = sd.query_devices()
        except Exception as exc:  # pylint: disable=broad-except
            self.write_log("Ошибка", f"Не смог получить список микрофонов: {exc}")
            return options

        for index, device in enumerate(devices):
            if int(device.get("max_input_channels", 0)) <= 0:
                continue
            name = str(device.get("name", f"Устройство {index}"))
            options.append((f"{index}: {name}", index))

        saved_id = self.get_saved_microphone_device_id()
        known_ids = {device_id for _label, device_id in options}
        if saved_id is not None and saved_id not in known_ids:
            options.append((f"{saved_id}: сохраненный микрофон недоступен", saved_id))
        return options

    def get_microphone_label(self, device_id: int | None) -> str:
        for label, option_device_id in self.get_microphone_options():
            if option_device_id == device_id:
                return label
        return "Системный микрофон"

    def audio_level_percent(self, data: bytes) -> int:
        if not data:
            return 0
        samples = array("h")
        samples.frombytes(data)
        if not samples:
            return 0
        peak = max(abs(sample) for sample in samples)
        return min(100, int((peak / 32767) * 100))

    def test_microphone_device(self, device_id: int | None, on_result=None) -> None:  # type: ignore[no-untyped-def]
        self.write_log("Система", "Проверяю микрофон. Скажите пару слов...")

        def worker() -> None:
            try:
                with sd.RawInputStream(
                    samplerate=SAMPLE_RATE,
                    blocksize=BLOCK_SIZE,
                    dtype="int16",
                    channels=1,
                    device=device_id,
                ) as stream:
                    total_bytes = 0
                    max_level = 0
                    for _ in range(8):
                        data, _overflowed = stream.read(BLOCK_SIZE)
                        total_bytes += len(data)
                        max_level = max(max_level, self.audio_level_percent(bytes(data)))
                if max_level < 2:
                    message = (
                        f"Микрофон открылся, но почти тишина: уровень {max_level}%. "
                        "Попробуйте выбрать другой вход, например физический Fifine, а не Voice.ai/виртуальный кабель."
                    )
                else:
                    message = f"Микрофон слышит звук: уровень до {max_level}%, получено {total_bytes} байт аудио."
                self.root.after(0, lambda msg=message: self.write_log("Система", msg))
                if on_result:
                    self.root.after(0, lambda msg=message: on_result(msg, max_level >= 2))
            except Exception as exc:  # pylint: disable=broad-except
                message = f"Микрофон не открылся: {exc}"
                self.root.after(0, lambda msg=message: self.write_log("Ошибка", msg))
                if on_result:
                    self.root.after(0, lambda msg=message: on_result(msg, False))

        threading.Thread(target=worker, daemon=True).start()

    def create_nav_button(self, app_id: str, title: str, row: int) -> None:
        button = tk.Button(
            self.nav_frame,
            text=f"  {title}",
            anchor="w",
            command=lambda selected=app_id: self.show_app(selected),
            bg=self.colors["soft"],
            fg=self.colors["text"],
            activebackground=self.colors["crimson"],
            activeforeground=self.colors["text"],
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=11,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        button.grid(row=row, column=0, sticky="ew", pady=(0, 7))
        self.nav_buttons[app_id] = button

    def build_dashboard(self, parent: tk.Frame) -> None:
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)
        _canvas, content = self.create_scrollable_area(parent, self.colors["panel_2"])
        content.grid_columnconfigure(0, weight=1)

        intro = tk.Frame(content, bg=self.colors["panel_2"])
        intro.grid(row=0, column=0, sticky="ew", padx=22, pady=(22, 14))
        intro.grid_columnconfigure(0, weight=1)

        kicker = tk.Label(
            intro,
            text="ЦЕНТР УПРАВЛЕНИЯ",
            fg=self.colors["gold"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 9, "bold"),
        )
        kicker.grid(row=0, column=0, sticky="w")

        title = tk.Label(
            intro,
            text="Всё важное в одном окне",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 22, "bold"),
        )
        title.grid(row=1, column=0, sticky="w", pady=(5, 0))

        description = tk.Label(
            intro,
            text="Запускайте профили ПК, музыку, сеть и голосового ассистента без лишних окон и ручных сценариев.",
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            wraplength=760,
            justify=tk.LEFT,
            font=("Segoe UI", 10),
        )
        description.grid(row=2, column=0, sticky="w", pady=(8, 0))

        quick = tk.Frame(content, bg=self.colors["panel_2"])
        quick.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 18))
        quick.grid_columnconfigure(0, weight=1)
        quick.grid_columnconfigure(1, weight=1)
        ttk.Button(quick, text="Открыть Пятницу", style="Accent.TButton", command=lambda: self.show_app("assistant")).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        ttk.Button(quick, text="Настройки", style="Settings.TButton", command=self.open_settings_window).grid(
            row=0, column=1, sticky="ew", padx=(8, 0)
        )

        cards = tk.Frame(content, bg=self.colors["panel_2"])
        cards.grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 22))
        cards.grid_columnconfigure(0, weight=1)
        cards.grid_columnconfigure(1, weight=1)
        self.dashboard_cards = []

        for index, app in enumerate(self.registry.all()):
            card = self.create_app_card(cards, app)
            self.dashboard_cards.append(card)
        self.layout_dashboard_cards()

    def layout_dashboard_cards(self) -> None:
        if not self.dashboard_cards:
            return
        columns = 1 if self.root.winfo_width() < 900 else 2
        parent = self.dashboard_cards[0].master
        for column in range(2):
            parent.grid_columnconfigure(column, weight=1 if column < columns else 0)
        for index, card in enumerate(self.dashboard_cards):
            card.grid_forget()
            row = index // columns
            column = index % columns
            padx = (0, 0) if columns == 1 else ((0, 10) if column == 0 else (10, 0))
            card.grid(row=row, column=column, sticky="nsew", padx=padx, pady=(0, 16))

    def create_app_card(self, parent: tk.Frame, app: HubApp) -> tk.Frame:
        card = tk.Frame(
            parent,
            bg=self.colors["soft"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        card.grid_columnconfigure(0, weight=1)

        status_text = "ГОТОВО" if app.status == "ready" else "СКОРО"
        status_bg = self.colors["green"] if app.status == "ready" else "#4b4433"

        accent = tk.Frame(card, bg=self.colors["gold"] if app.status == "ready" else self.colors["dim"], height=3)
        accent.grid(row=0, column=0, sticky="ew")

        top = tk.Frame(card, bg=self.colors["soft"])
        top.grid(row=1, column=0, sticky="ew", padx=16, pady=(16, 8))
        top.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            top,
            text=app.title,
            fg=self.colors["text"],
            bg=self.colors["soft"],
            font=("Segoe UI", 14, "bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        status = tk.Label(
            top,
            text=status_text,
            fg=self.colors["text"],
            bg=status_bg,
            padx=11,
            pady=5,
            font=("Segoe UI", 8, "bold"),
        )
        status.grid(row=0, column=1, sticky="e")

        subtitle = tk.Label(
            card,
            text=app.subtitle,
            fg=self.colors["gold"],
            bg=self.colors["soft"],
            font=("Segoe UI", 9, "bold"),
        )
        subtitle.grid(row=2, column=0, sticky="w", padx=16)

        description = tk.Label(
            card,
            text=app.description,
            fg=self.colors["muted"],
            bg=self.colors["soft"],
            wraplength=360,
            justify=tk.LEFT,
            font=("Segoe UI", 10),
        )
        description.grid(row=3, column=0, sticky="ew", padx=16, pady=(8, 16))

        action_text = app.action_label if app.status == "ready" else "Открыть заготовку"
        action = ttk.Button(
            card,
            text=action_text,
            style="Accent.TButton" if app.status == "ready" else "Ghost.TButton",
            command=lambda app_id=app.app_id: self.show_app(app_id),
        )
        action.grid(row=4, column=0, sticky="w", padx=16, pady=(0, 16))
        return card

    def create_placeholder_frame(self, app: HubApp) -> tk.Frame:
        frame = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        title = tk.Label(
            frame,
            text=app.title,
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 20, "bold"),
        )
        title.grid(row=0, column=0, sticky="w", padx=18, pady=(18, 6))

        subtitle = tk.Label(
            frame,
            text=f"{app.subtitle} · {app.category}",
            fg=self.colors["gold"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 10, "bold"),
        )
        subtitle.grid(row=1, column=0, sticky="w", padx=18)

        body = tk.Label(
            frame,
            text=(
                f"{app.description}\n\n"
                "Каркас уже создан: приложение есть в реестре, в навигации и на главной странице. "
                "Следующий шаг - заменить эту заготовку полноценным экраном."
            ),
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            wraplength=760,
            justify=tk.LEFT,
            font=("Segoe UI", 11),
        )
        body.grid(row=2, column=0, sticky="nw", padx=18, pady=(18, 18))

        back = ttk.Button(frame, text="На главную", style="Ghost.TButton", command=lambda: self.show_app("hub"))
        back.grid(row=3, column=0, sticky="w", padx=18, pady=(0, 18))
        return frame

    def load_icon_image(self, path: str, max_size: int = 42) -> tk.PhotoImage | None:
        if not path or not os.path.isfile(path):
            return None
        try:
            image = tk.PhotoImage(file=path)
        except tk.TclError:
            return None
        max_dimension = max(image.width(), image.height())
        factor = max(1, (max_dimension + max_size - 1) // max_size)
        if factor > 1:
            image = image.subsample(factor, factor)
        self.icon_images.append(image)
        return image

    def create_icon_tile(
        self,
        parent: tk.Widget,
        title: str,
        icon_text: str,
        command,  # type: ignore[no-untyped-def]
        image_path: str = "",
    ) -> tk.Frame:
        tile = tk.Frame(
            parent,
            bg=self.colors["soft"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
            cursor="hand2",
        )
        tile.grid_columnconfigure(1, weight=1)

        image = self.load_icon_image(image_path)
        if image:
            icon = tk.Label(tile, image=image, bg=self.colors["soft"], cursor="hand2")
        else:
            icon = tk.Label(
                tile,
                text=icon_text[:3].upper(),
                fg=self.colors["panel"],
                bg=self.colors["gold_2"],
                width=4,
                height=2,
                font=("Segoe UI", 10, "bold"),
                cursor="hand2",
            )
        icon.grid(row=0, column=0, sticky="w", padx=10, pady=10)

        name = tk.Label(
            tile,
            text=title,
            fg=self.colors["text"],
            bg=self.colors["soft"],
            anchor="w",
            justify=tk.LEFT,
            wraplength=260,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        name.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=10)

        for widget in (tile, icon, name):
            widget.bind("<Button-1>", lambda _event, action=command: action())
        return tile

    def create_profiles_frame(self) -> tk.Frame:
        frame = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        _canvas, content = self.create_scrollable_area(frame, self.colors["panel_2"])
        content.grid_columnconfigure(0, weight=1)

        header = tk.Frame(content, bg=self.colors["panel_2"])
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 12))
        header.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            header,
            text="Профили ПК",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 20, "bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        subtitle = tk.Label(
            header,
            text="Игры: VPN off + Zapret on. Работа: Zapret off + VPN on.",
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 10),
        )
        subtitle.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.profiles_status_label = tk.Label(
            content,
            text="Статус ещё не загружен.",
            fg=self.colors["muted"],
            bg=self.colors["panel_3"],
            wraplength=760,
            justify=tk.LEFT,
            padx=14,
            pady=12,
            font=("Segoe UI", 10),
        )
        self.profiles_status_label.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 14))

        self.pc_load_label = tk.Label(
            content,
            text="Нагрузка: проверяю...",
            fg=self.colors["muted"],
            bg=self.colors["input"],
            wraplength=760,
            justify=tk.LEFT,
            padx=14,
            pady=10,
            font=("Segoe UI", 10, "bold"),
        )
        self.pc_load_label.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))

        columns = tk.Frame(content, bg=self.colors["panel_2"])
        columns.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 14))
        columns.grid_columnconfigure(0, weight=1)
        columns.grid_columnconfigure(1, weight=1)

        game_section = tk.Frame(columns, bg=self.colors["panel_2"])
        game_section.grid(row=0, column=0, sticky="new", padx=(0, 10))
        game_section.grid_columnconfigure(0, weight=1)

        game_title = tk.Label(
            game_section,
            text="Игры Steam",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 14, "bold"),
        )
        game_title.grid(row=0, column=0, sticky="w", pady=(0, 10))

        cleanup_button = ttk.Button(
            game_section,
            text="Выключить всё лишнее",
            style="Settings.TButton",
            command=self.cleanup_pc_processes,
        )
        cleanup_button.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        game_profile = ttk.Button(
            game_section,
            text="Включить режим Игры",
            style="Accent.TButton",
            command=self.apply_game_profile,
        )
        game_profile.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        self.games_frame = tk.Frame(game_section, bg=self.colors["panel_2"])
        self.games_frame.grid(row=3, column=0, sticky="ew")
        self.games_frame.grid_columnconfigure(0, weight=1)

        work_section = tk.Frame(columns, bg=self.colors["panel_2"])
        work_section.grid(row=0, column=1, sticky="new", padx=(10, 0))
        work_section.grid_columnconfigure(0, weight=1)

        work_title = tk.Label(
            work_section,
            text="Рабочие приложения",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 14, "bold"),
        )
        work_title.grid(row=0, column=0, sticky="w", pady=(0, 10))

        work_profile = ttk.Button(
            work_section,
            text="Включить режим Работа",
            style="Accent.TButton",
            command=self.apply_work_profile,
        )
        work_profile.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        work_actions = tk.Frame(work_section, bg=self.colors["panel_2"])
        work_actions.grid(row=2, column=0, sticky="ew")
        work_actions.grid_columnconfigure(0, weight=1)

        self.work_apps_frame = work_actions

        open_all = ttk.Button(
            work_section,
            text="Открыть все рабочие приложения",
            style="Settings.TButton",
            command=self.launch_all_work_apps,
        )
        open_all.grid(row=3, column=0, sticky="ew", pady=(10, 0))

        refresh_btn = ttk.Button(
            content,
            text="Обновить статус",
            style="Settings.TButton",
            command=self.refresh_profiles_status,
        )
        refresh_btn.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 14))

        self.profiles_log = tk.Text(
            content,
            height=8,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Consolas", 10),
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["gold_2"],
            relief=tk.FLAT,
            padx=12,
            pady=12,
            bd=0,
        )
        self.profiles_log.grid(row=5, column=0, sticky="ew", padx=18, pady=(0, 18))

        self.load_profile_shortcuts()
        self.root.after(600, self.refresh_profiles_status)
        self.schedule_profiles_load_update(900)
        return frame

    def write_profiles_log(self, text: str) -> None:
        self.profiles_log.configure(state=tk.NORMAL)
        self.profiles_log.insert(tk.END, f"{text}\n")
        self.profiles_log.see(tk.END)
        self.profiles_log.configure(state=tk.DISABLED)

    def load_profile_shortcuts(self) -> None:
        self.steam_games = list_steam_games()
        for child in self.games_frame.winfo_children():
            child.destroy()
        for child in self.work_apps_frame.winfo_children():
            child.destroy()
        self.icon_images.clear()

        if not self.steam_games:
            empty = tk.Label(
                self.games_frame,
                text="Steam-игры не найдены.",
                fg=self.colors["muted"],
                bg=self.colors["panel_2"],
                font=("Segoe UI", 10),
            )
            empty.grid(row=0, column=0, sticky="w")
        else:
            for index, game in enumerate(self.steam_games):
                initials = "".join(part[:1] for part in game.name.split()[:2]) or "ST"
                tile = self.create_icon_tile(
                    self.games_frame,
                    title=game.name,
                    icon_text=initials,
                    image_path=game.icon_path,
                    command=lambda selected=game: self.launch_game(selected),
                )
                tile.grid(row=index, column=0, sticky="ew", pady=(0, 8))

        self.work_apps = get_work_apps()

        for index, app in enumerate(self.work_apps):
            tile = self.create_icon_tile(
                self.work_apps_frame,
                title=app.title,
                icon_text=app.icon_text,
                command=lambda selected=app: self.launch_work_app_button(selected),
            )
            tile.grid(row=index, column=0, sticky="ew", pady=(0, 8))

    def schedule_profiles_load_update(self, delay_ms: int = 5000) -> None:
        if self.app_closing:
            return
        if self.profiles_load_after_id:
            self.root.after_cancel(self.profiles_load_after_id)
        self.profiles_load_after_id = self.root.after(delay_ms, self.refresh_profiles_load_status_async)

    def refresh_profiles_load_status_async(self) -> None:
        if self.profiles_load_after_id:
            try:
                self.root.after_cancel(self.profiles_load_after_id)
            except tk.TclError:
                pass
        self.profiles_load_after_id = None
        if self.app_closing:
            return
        if self.profiles_load_refreshing:
            self.schedule_profiles_load_update(2500)
            return
        self.profiles_load_refreshing = True

        def worker() -> None:
            try:
                load_status = get_pc_load_status()
            except Exception as exc:  # pylint: disable=broad-except
                if self.app_closing:
                    return
                try:
                    self.root.after(0, lambda error=exc: self.finish_profiles_load_status(None, error))
                except (RuntimeError, tk.TclError):
                    pass
                return
            if self.app_closing:
                return
            try:
                self.root.after(0, lambda status=load_status: self.finish_profiles_load_status(status, None))
            except (RuntimeError, tk.TclError):
                pass

        threading.Thread(target=worker, daemon=True).start()

    def finish_profiles_load_status(self, load_status, error: Exception | None) -> None:  # type: ignore[no-untyped-def]
        self.profiles_load_refreshing = False
        if self.app_closing:
            return
        if error:
            self.pc_load_label.config(text=f"Нагрузка: ошибка обновления\nПроверка майнеров: {error}")
        elif load_status is not None:
            cpu_text = f"{load_status.cpu_percent}%" if load_status.cpu_percent is not None else "н/д"
            gpu_text = f"{load_status.gpu_percent}%" if load_status.gpu_percent is not None else "н/д"
            now_text = time.strftime("%H:%M:%S")
            self.pc_load_label.config(
                text=(
                    f"Нагрузка: CPU {cpu_text}, GPU {gpu_text}  •  обновлено {now_text}\n"
                    f"Проверка майнеров: {load_status.miner_warning}"
                )
            )
        self.schedule_profiles_load_update(5000)

    def refresh_profiles_status(self) -> None:
        try:
            vpn_status = get_vpn_status(self.vpn_root)
            zapret_status = get_status(self.zapret_root)
            self.vpn_root = vpn_status.root
            self.zapret_root = zapret_status.root
            vpn_text = "запущен" if vpn_status.v2rayn_running else "не запущен"
            zapret_text = zapret_status.service_state
            games_text = f"{len(self.steam_games)} игр" if self.steam_games else "игры не найдены"
            self.profiles_status_label.config(
                text=(
                    f"VPN: {vpn_text}, TUN: {vpn_status.tun_adapter_status}, proxy: {vpn_status.system_proxy}\n"
                    f"Zapret: {zapret_text}, стратегия: {zapret_status.installed_strategy or 'не установлена'}\n"
                    f"Steam: {games_text}\n"
                    "Игры: VPN выключен, Zapret включен. Работа: Zapret выключен, VPN включен."
                )
            )
            self.refresh_profiles_load_status_async()
        except Exception as exc:  # pylint: disable=broad-except
            self.profiles_status_label.config(text=f"Не смог обновить статус профилей: {exc}")

    def cleanup_pc_processes(self) -> None:
        confirmed = messagebox.askyesno(
            "Выключить всё лишнее",
            (
                "Хаб закроет пользовательские приложения, кроме самого хаба, SteelSeries, Discord, Zapret, "
                "Telegram Desktop, TgWsProxy, Steam, NVIDIA и системных процессов.\n\nПродолжить?"
            ),
        )
        if not confirmed:
            return

        self.begin_background_work("Закрываю лишнее")
        self.write_profiles_log("Закрываю лишние процессы по белому списку...")

        def worker() -> None:
            try:
                results = close_everything_except_allowed()
            except Exception as exc:  # pylint: disable=broad-except
                self.root.after(0, lambda error=exc: self.write_profiles_log(f"Ошибка очистки: {error}"))
            else:
                def finish() -> None:
                    if not results:
                        self.write_profiles_log("Лишних процессов для закрытия не нашёл.")
                    else:
                        for line in results[:40]:
                            self.write_profiles_log(line)
                        if len(results) > 40:
                            self.write_profiles_log(f"...и ещё {len(results) - 40}.")
                    self.refresh_profiles_status()

                self.root.after(0, finish)
            finally:
                self.root.after(0, self.finish_background_work)

        threading.Thread(target=worker, daemon=True).start()

    def apply_game_profile(self) -> None:
        self.write_profiles_log("Включаю профиль Игры: выключаю VPN и включаю Zapret.")
        vpn_message = disable_vpn(self.vpn_root)
        self.write_profiles_log(vpn_message)
        self.write_log("Система", vpn_message)

        def enable_zapret_for_games() -> None:
            self.zapret_root = find_zapret_root()
            strategies = list_strategies(self.zapret_root)
            strategy = get_default_strategy(strategies)
            if strategy:
                zapret_message = install_strategy(strategy, self.zapret_root)
            else:
                zapret_message = "Не нашёл стратегию Zapret для игрового профиля."
            self.write_profiles_log(zapret_message)
            self.write_log("Система", zapret_message)

        self.root.after(1500, enable_zapret_for_games)
        self.root.after(5000, self.refresh_profiles_status)
        self.root.after(5500, self.refresh_vpn_status)
        self.root.after(5500, self.refresh_zapret_status)

    def apply_work_profile(self) -> None:
        self.write_profiles_log("Включаю профиль Работа: выключаю Zapret и включаю VPN.")
        zapret_message = remove_services(self.zapret_root)
        self.write_profiles_log(zapret_message)
        self.write_log("Система", zapret_message)

        def enable_vpn_for_work() -> None:
            self.vpn_root = find_v2rayn_root()
            routes = list_routes(self.vpn_root)
            route = get_default_route(routes)
            vpn_message = enable_vpn(route, self.vpn_root)
            self.write_profiles_log(vpn_message)
            self.write_log("Система", vpn_message)

        self.root.after(1500, enable_vpn_for_work)
        self.root.after(5000, self.refresh_profiles_status)
        self.root.after(5500, self.refresh_vpn_status)
        self.root.after(5500, self.refresh_zapret_status)

    def launch_game(self, game: SteamGame) -> None:
        try:
            message = launch_steam_game(game)
        except OSError as exc:
            message = f"Не смог запустить {game.name}: {exc}"
        self.write_profiles_log(message)
        self.write_log("Система", message)

    def launch_work_app_button(self, app: WorkApp) -> None:
        try:
            message = launch_work_app(app)
        except OSError as exc:
            message = f"Не смог открыть {app.title}: {exc}"
        self.write_profiles_log(message)
        self.write_log("Система", message)

    def launch_all_work_apps(self) -> None:
        for message in launch_work_apps():
            self.write_profiles_log(message)
            self.write_log("Система", message)

    def create_music_frame(self) -> tk.Frame:
        frame = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        body = tk.Frame(frame, bg=self.colors["panel_2"])
        body.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)
        body.grid_rowconfigure(1, weight=1)
        body.grid_rowconfigure(2, weight=1)
        body.grid_columnconfigure(0, weight=3, minsize=430)
        body.grid_columnconfigure(1, weight=2, minsize=320)

        player_panel = tk.Frame(body, bg=self.colors["panel"], highlightbackground=self.colors["line_hot"], highlightthickness=1)
        player_panel.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=(0, 14))
        player_panel.grid_rowconfigure(2, weight=1)
        player_panel.grid_columnconfigure(0, weight=1)

        player_header = tk.Frame(player_panel, bg=self.colors["panel"])
        player_header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        player_header.grid_columnconfigure(0, weight=1)

        now_kicker = tk.Label(
            player_header,
            text="Сейчас играет",
            fg=self.colors["gold"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        now_kicker.grid(row=0, column=0, sticky="w")

        self.music_now_label = tk.Label(
            player_header,
            text="Выберите трек из библиотеки.",
            fg=self.colors["text"],
            bg=self.colors["panel"],
            wraplength=560,
            justify=tk.LEFT,
            anchor="w",
            font=("Segoe UI", 18, "bold"),
        )
        self.music_now_label.grid(row=1, column=0, sticky="ew", pady=(4, 0))

        self.music_progress_label = tk.Label(
            player_header,
            text="0:00 / 0:00",
            fg=self.colors["muted"],
            bg=self.colors["panel"],
            font=("Segoe UI", 10, "bold"),
        )
        self.music_progress_label.grid(row=2, column=0, sticky="w", pady=(8, 0))

        self.music_state_label = tk.Label(
            player_header,
            text="Готов к воспроизведению",
            fg=self.colors["dim"],
            bg=self.colors["panel"],
            font=("Segoe UI", 9, "bold"),
        )
        self.music_state_label.grid(row=3, column=0, sticky="w", pady=(4, 0))

        self.music_visualizer = tk.Canvas(
            player_panel,
            height=MUSIC_VISUALIZER_HEIGHT,
            bg=self.colors["input"],
            highlightthickness=0,
            bd=0,
            cursor="tcross",
        )
        self.music_visualizer.grid(row=1, column=0, sticky="ew", padx=18, pady=(4, 14))
        self.music_visualizer.bind("<ButtonPress-1>", self.start_music_visualizer_interaction)
        self.music_visualizer.bind("<B1-Motion>", self.drag_music_visualizer_interaction)
        self.music_visualizer.bind("<ButtonRelease-1>", self.finish_music_visualizer_interaction)
        self.music_visualizer.bind("<Double-Button-1>", self.burst_music_visualizer)
        self.music_visualizer.bind("<Button-3>", self.clear_music_visualizer_interactions)

        transport = tk.Frame(player_panel, bg=self.colors["panel"])
        transport.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 18))
        transport.grid_columnconfigure(0, weight=1)

        self.music_timeline = tk.Canvas(
            transport,
            height=38,
            bg=self.colors["panel"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.music_timeline.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.music_timeline.bind("<Configure>", lambda _event: self.draw_music_timeline())
        self.music_timeline.bind("<ButtonPress-1>", self.start_music_seek)
        self.music_timeline.bind("<B1-Motion>", self.drag_music_seek)
        self.music_timeline.bind("<ButtonRelease-1>", self.finish_music_seek)

        controls = tk.Frame(transport, bg=self.colors["panel"])
        controls.grid(row=1, column=0, sticky="ew")
        for column in range(3):
            controls.grid_columnconfigure(column, weight=1)

        ttk.Button(controls, text="Назад", style="Ghost.TButton", command=self.previous_music_track).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        self.music_play_pause_button = ttk.Button(
            controls,
            text="Play",
            style="Accent.TButton",
            command=self.toggle_music_play_pause,
        )
        self.music_play_pause_button.grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(controls, text="Дальше", style="Ghost.TButton", command=self.next_music_track).grid(
            row=0, column=2, sticky="ew", padx=(8, 0)
        )

        bottom_controls = tk.Frame(transport, bg=self.colors["panel"])
        bottom_controls.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        bottom_controls.grid_columnconfigure(1, weight=1)

        volume_label = tk.Label(
            bottom_controls,
            text="Громкость",
            fg=self.colors["muted"],
            bg=self.colors["panel"],
            font=("Segoe UI", 10, "bold"),
        )
        volume_label.grid(row=0, column=1, sticky="e", padx=(0, 8))

        self.music_volume_var = tk.IntVar(value=self.music_volume_value)
        self.music_volume_canvas = tk.Canvas(
            bottom_controls,
            width=150,
            height=28,
            bg=self.colors["panel"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.music_volume_canvas.grid(row=0, column=2, sticky="e")
        self.music_volume_canvas.bind("<Configure>", lambda _event: self.draw_music_volume())
        self.music_volume_canvas.bind("<ButtonPress-1>", self.update_music_volume_from_event)
        self.music_volume_canvas.bind("<B1-Motion>", self.update_music_volume_from_event)

        device_label = tk.Label(
            bottom_controls,
            text="Вывод",
            fg=self.colors["muted"],
            bg=self.colors["panel"],
            font=("Segoe UI", 10, "bold"),
        )
        device_label.grid(row=1, column=1, sticky="e", padx=(0, 8), pady=(10, 0))

        self.music_output_device_buttons_frame = tk.Frame(bottom_controls, bg=self.colors["panel"])
        self.music_output_device_buttons_frame.grid(row=1, column=2, sticky="e", pady=(10, 0))
        self.refresh_music_output_devices()

        online = tk.Frame(body, bg=self.colors["soft"], highlightbackground=self.colors["line"], highlightthickness=1)
        online.grid(row=0, column=1, sticky="ew", pady=(0, 14))
        online.grid_columnconfigure(0, weight=0)
        online.grid_columnconfigure(1, weight=1)
        online.grid_columnconfigure(2, weight=0)
        online.grid_columnconfigure(3, weight=0)

        online_title = tk.Label(
            online,
            text="Поиск",
            fg=self.colors["gold"],
            bg=self.colors["soft"],
            font=("Segoe UI", 12, "bold"),
        )
        online_title.grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 8))

        self.vps_relay_badge = tk.Label(
            online,
            text="VPS: подключение",
            fg=self.colors["panel"],
            bg=self.colors["gold_2"],
            padx=10,
            pady=5,
            font=("Segoe UI", 8, "bold"),
        )
        self.vps_relay_badge.grid(row=0, column=2, columnspan=2, sticky="e", padx=14, pady=(12, 6))

        self.online_music_query_var = tk.StringVar()
        source_values = list(self.online_music_source_by_label.keys())
        online_source = ttk.Combobox(
            online,
            textvariable=self.online_music_source_var,
            values=source_values,
            state="readonly",
            style="Modern.TCombobox",
            width=14,
        )
        online_source.grid(row=1, column=0, sticky="ew", padx=(14, 8))

        online_entry = tk.Entry(
            online,
            textvariable=self.online_music_query_var,
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["gold_2"],
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        online_entry.grid(row=1, column=1, sticky="ew", ipady=8, padx=(0, 8))
        online_entry.bind("<Return>", lambda _event: self.search_online_music_ui())

        ttk.Button(online, text="Найти", style="Accent.TButton", command=self.search_online_music_ui).grid(
            row=1, column=2, sticky="ew", padx=(0, 8)
        )
        ttk.Button(online, text="Получить", style="Settings.TButton", command=self.download_selected_online_track).grid(
            row=1, column=3, sticky="ew", padx=(0, 14)
        )

        self.online_music_results_listbox = tk.Listbox(
            online,
            height=4,
            bg=self.colors["input"],
            fg=self.colors["text"],
            selectbackground=self.colors["crimson"],
            selectforeground=self.colors["text"],
            activestyle="none",
            relief=tk.FLAT,
            bd=0,
            font=("Segoe UI", 10),
            highlightthickness=0,
        )
        self.online_music_results_listbox.grid(row=2, column=0, columnspan=4, sticky="ew", padx=14, pady=(10, 0))

        self.online_music_status_label = tk.Label(
            online,
            text="Основной поиск открывает @mus_vir_bot в Telegram Desktop. Запрос копируется в буфер.",
            fg=self.colors["dim"],
            bg=self.colors["soft"],
            justify=tk.LEFT,
            anchor="w",
            font=("Segoe UI", 9),
        )
        self.online_music_status_label.grid(row=3, column=0, columnspan=4, sticky="ew", padx=14, pady=(8, 14))

        library_shell = tk.Frame(body, bg=self.colors["soft"], highlightbackground=self.colors["line"], highlightthickness=1)
        library_shell.grid(row=1, column=1, rowspan=2, sticky="nsew")
        library_shell.grid_rowconfigure(1, weight=1)
        library_shell.grid_columnconfigure(0, weight=1)

        library_header = tk.Frame(library_shell, bg=self.colors["soft"])
        library_header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=14, pady=(14, 0))
        library_header.grid_columnconfigure(0, weight=1)

        library_title = tk.Label(
            library_header,
            text="Библиотека",
            fg=self.colors["text"],
            bg=self.colors["soft"],
            font=("Segoe UI", 12, "bold"),
        )
        library_title.grid(row=0, column=0, sticky="w")

        ttk.Button(library_header, text="Папка", style="Settings.TButton", command=self.choose_music_folder).grid(
            row=0, column=1, sticky="e", padx=(8, 0)
        )
        ttk.Button(library_header, text="Обновить", style="Settings.TButton", command=self.load_music_library).grid(
            row=0, column=2, sticky="e", padx=(8, 0)
        )
        ttk.Button(library_header, text="Удалить", style="Ghost.TButton", command=self.delete_selected_music_track).grid(
            row=0, column=3, sticky="e", padx=(8, 0)
        )

        self.music_library_canvas = tk.Canvas(
            library_shell,
            bg=self.colors["soft"],
            highlightthickness=0,
            bd=0,
        )
        self.music_library_canvas.grid(row=1, column=0, sticky="nsew", padx=(14, 0), pady=14)
        self.music_library_frame = tk.Frame(self.music_library_canvas, bg=self.colors["soft"])
        self.music_library_window = self.music_library_canvas.create_window(
            (0, 0),
            window=self.music_library_frame,
            anchor="nw",
        )
        self.music_library_canvas.bind(
            "<Configure>",
            lambda event: (
                self.music_library_canvas.itemconfigure(self.music_library_window, width=event.width),
                self.music_library_canvas.configure(scrollregion=self.music_library_canvas.bbox("all")),
            ),
        )
        self.music_library_frame.bind(
            "<Configure>",
            lambda _event: self.music_library_canvas.configure(scrollregion=self.music_library_canvas.bbox("all")),
        )

        music_scroll = ttk.Scrollbar(library_shell, orient=tk.VERTICAL, command=self.music_library_canvas.yview)
        music_scroll.grid(row=1, column=1, sticky="ns", padx=(8, 14), pady=14)
        self.music_library_canvas.configure(yscrollcommand=music_scroll.set)

        self.load_music_library()
        self.start_mobile_music_server()
        self.start_vps_music_relay()
        self.draw_music_timeline()
        self.draw_music_volume()
        self.schedule_music_status_update()
        self.schedule_music_visualizer_update()
        return frame

    def start_mobile_music_server(self) -> None:
        if self.mobile_music_server is None:
            self.mobile_music_server = MobileMusicServer(self)
        try:
            self.mobile_music_server.start()
        except OSError as exc:
            if hasattr(self, "mobile_music_url_label"):
                self.mobile_music_url_label.config(text=f"Не смог запустить сервер телефона: {exc}")
            self.write_log("Ошибка", f"Мобильная музыка: {exc}")
            return
        self.update_mobile_music_remote_status()

    def get_preferred_mobile_music_note(self) -> tuple[str, str]:
        if not self.mobile_music_server:
            return "", ""
        notes = self.mobile_music_server.url_notes
        preferred = next((item for item in notes if "Tailscale" in item["label"]), None)
        preferred = preferred or (notes[0] if notes else {"url": self.mobile_music_server.url, "label": "адрес хаба"})
        return str(preferred["url"]), str(preferred["label"])

    def update_mobile_music_remote_status(self) -> None:
        if not self.mobile_music_server:
            self.start_mobile_music_server()
            return
        if hasattr(self, "mobile_music_url_label"):
            self.mobile_music_url_label.config(
                text=(
                    f"Откройте приложение на телефоне. Оно само подключится к:\n"
                    f"{self.vps_relay_url_var.get().strip() or DEFAULT_RELAY_SERVER_URL}\n"
                    "GitHub, Cloudflare, Gist и локальные адреса больше не нужны."
                )
            )

    def fill_github_mobile_url(self) -> None:
        if not self.mobile_music_server:
            self.start_mobile_music_server()
        preferred_url = self.cloudflare_tunnel.url if self.cloudflare_tunnel.is_running() else ""
        if not preferred_url:
            preferred_url, _label = self.get_preferred_mobile_music_note()
        if preferred_url:
            self.github_mobile_url_var.set(preferred_url)
            self.github_mobile_status_var.set("Взял текущую ссылку пульта. Теперь можно публиковать в Gist.")
        else:
            self.github_mobile_status_var.set("Не нашёл ссылку пульта. Проверьте, запущен ли сервер телефона.")

    def start_cloudflare_mobile_tunnel(self) -> None:
        if not self.mobile_music_server:
            self.start_mobile_music_server()
        if not self.mobile_music_server or not self.mobile_music_server.port:
            self.cloudflare_mobile_status_var.set("Cloudflare: не запущен локальный сервер телефона.")
            return

        target_url = f"http://127.0.0.1:{self.mobile_music_server.port}"
        self.cloudflare_mobile_status_var.set("Cloudflare: запускаю онлайн-ссылку...")
        self.begin_background_work("Поднимаю Cloudflare")

        def worker() -> None:
            try:
                url = self.cloudflare_tunnel.start(target_url)
            except Exception as exc:
                self.root.after(0, lambda error=exc: self.finish_cloudflare_mobile_tunnel_error(error))
            else:
                self.root.after(0, lambda online_url=url: self.finish_cloudflare_mobile_tunnel(online_url))
            finally:
                self.root.after(0, self.finish_background_work)

        threading.Thread(target=worker, daemon=True).start()

    def finish_cloudflare_mobile_tunnel(self, url: str) -> None:
        self.github_mobile_url_var.set(url)
        self.save_github_mobile_settings()
        self.cloudflare_mobile_status_var.set(
            f"Cloudflare: онлайн.\n{url}\nЭта ссылка уже подставлена для APK/Gist."
        )
        self.update_mobile_music_remote_status()
        self.write_log("Система", f"Cloudflare tunnel готов: {url}")
        if self.github_mobile_token_var.get().strip():
            self.github_mobile_status_var.set("Cloudflare-ссылка готова. Автоматически публикую её для APK...")
            self.publish_github_mobile_link(show_token_hint=False)
        else:
            self.github_mobile_status_var.set(
                "Cloudflare-ссылка готова. Вставьте GitHub token и нажмите «Опубликовать», чтобы APK открыл её."
            )

    def finish_cloudflare_mobile_tunnel_error(self, error: Exception) -> None:
        self.cloudflare_mobile_status_var.set(f"Cloudflare: ошибка запуска. {error}")
        self.write_log("Ошибка", f"Cloudflare tunnel: {error}")

    def stop_cloudflare_mobile_tunnel(self) -> None:
        self.cloudflare_tunnel.stop()
        self.cloudflare_mobile_status_var.set("Cloudflare: выключен.")
        self.write_log("Система", "Cloudflare tunnel остановлен.")

    def start_vps_music_relay(self) -> None:
        if not self.mobile_music_server:
            self.start_mobile_music_server()
        settings = read_settings()
        settings["vps_relay_url"] = self.vps_relay_url_var.get().strip() or DEFAULT_RELAY_SERVER_URL
        settings["vps_relay_secret"] = self.vps_relay_secret
        write_settings(settings)
        self.vps_music_relay = VpsMusicRelayClient(
            self,
            settings["vps_relay_url"],
            self.vps_relay_secret,
        )
        self.vps_music_relay.start()
        if hasattr(self, "vps_relay_badge"):
            self.vps_relay_badge.config(text="VPS: подключение", bg=self.colors["gold_2"], fg=self.colors["panel"])
        self.vps_relay_status_var.set(
            f"VPS: подключаюсь к {settings['vps_relay_url']}\n"
            f"Телефон: {settings['vps_relay_url']}"
        )
        self.write_log("Система", f"VPS-пульт включён: {settings['vps_relay_url']}")
        self.update_vps_relay_status()

    def stop_vps_music_relay(self) -> None:
        if self.vps_music_relay:
            self.vps_music_relay.stop()
            self.vps_music_relay = None
        if hasattr(self, "vps_relay_badge"):
            self.vps_relay_badge.config(text="VPS: выкл", bg=self.colors["chip"], fg=self.colors["muted"])
        self.vps_relay_status_var.set("VPS: выключен.")
        self.write_log("Система", "VPS-пульт остановлен.")

    def update_vps_relay_status(self) -> None:
        if not self.vps_music_relay or not self.vps_music_relay.is_running():
            return
        relay = self.vps_music_relay
        if relay.last_error:
            self.vps_relay_status_var.set(f"VPS: ошибка связи.\n{relay.last_error}")
            if hasattr(self, "vps_relay_badge"):
                self.vps_relay_badge.config(text="VPS: ошибка", bg=self.colors["danger"], fg=self.colors["text"])
        elif relay.last_ok_at:
            self.vps_relay_status_var.set(
                f"VPS: онлайн.\nТелефон: {relay.server_url}\nОткройте APK, код не нужен."
            )
            if hasattr(self, "vps_relay_badge"):
                self.vps_relay_badge.config(text="VPS: онлайн", bg=self.colors["green"], fg=self.colors["text"])
        self.root.after(1500, self.update_vps_relay_status)

    def save_github_mobile_settings(self) -> None:
        settings = read_settings()
        token = self.github_mobile_token_var.get().strip()
        gist_id = self.github_mobile_gist_var.get().strip()
        raw_url = self.github_mobile_raw_var.get().strip()
        url = self.github_mobile_url_var.get().strip()
        if token:
            settings["github_mobile_token"] = token
        else:
            settings.pop("github_mobile_token", None)
        if gist_id:
            settings["github_mobile_gist_id"] = gist_id
        else:
            settings.pop("github_mobile_gist_id", None)
        if raw_url:
            settings["github_mobile_raw_url"] = raw_url
        else:
            settings.pop("github_mobile_raw_url", None)
        if url:
            settings["github_mobile_url"] = url
        else:
            settings.pop("github_mobile_url", None)
        write_settings(settings)

    def publish_github_mobile_link(self, show_token_hint: bool = True) -> None:
        if not self.mobile_music_server:
            self.start_mobile_music_server()
        url = self.github_mobile_url_var.get().strip()
        if not url:
            self.fill_github_mobile_url()
            url = self.github_mobile_url_var.get().strip()
        if not url:
            self.github_mobile_status_var.set("Нечего публиковать: ссылка пульта пустая.")
            return

        token = self.github_mobile_token_var.get().strip()
        if not token:
            self.github_mobile_status_var.set("Нужен GitHub token с правом gist.")
            if show_token_hint:
                messagebox.showinfo(
                    "GitHub token",
                    "Создайте GitHub token с правом gist, вставьте его в поле Token и нажмите «Опубликовать».",
                )
            return

        gist_id = self.github_mobile_gist_var.get().strip()
        pair_code = self.mobile_music_server.pair_code if self.mobile_music_server else ""
        link = GitHubMobileLink(url=url, code=pair_code, updated_at=now_stamp())
        self.save_github_mobile_settings()
        self.github_mobile_status_var.set("Публикую ссылку в GitHub Gist...")
        self.begin_background_work("Публикую ссылку")

        def worker() -> None:
            try:
                result = create_or_update_mobile_link_gist(token, gist_id, link)
            except Exception as exc:
                self.root.after(0, lambda error=exc: self.finish_github_mobile_publish_error(error))
            else:
                self.root.after(
                    0,
                    lambda publish_result=result: self.finish_github_mobile_publish(
                        publish_result.gist_id,
                        publish_result.html_url,
                        publish_result.raw_url,
                    ),
                )
            finally:
                self.root.after(0, self.finish_background_work)

        threading.Thread(target=worker, daemon=True).start()

    def finish_github_mobile_publish(self, gist_id: str, html_url: str, raw_url: str) -> None:
        self.github_mobile_gist_var.set(gist_id)
        if raw_url:
            self.github_mobile_raw_var.set(raw_url)
        self.save_github_mobile_settings()
        gist_text = html_url or f"https://gist.github.com/{gist_id}"
        apk_key = raw_url or gist_id
        self.github_mobile_status_var.set(
            f"Готово. Для APK лучше использовать APK URL, не Gist ID:\n{apk_key}\nСтраница: {gist_text}"
        )
        self.write_log("Система", f"Мобильная ссылка опубликована в GitHub Gist: {gist_id}")

    def finish_github_mobile_publish_error(self, error: Exception) -> None:
        self.github_mobile_status_var.set(f"GitHub не принял ссылку: {error}")
        self.write_log("Ошибка", f"GitHub Gist: {error}")

    def refresh_mobile_music_pair_code(self) -> None:
        if not self.mobile_music_server:
            self.start_mobile_music_server()
            return
        self.mobile_music_server.rotate_pair_code()
        self.update_mobile_music_remote_status()
        self.write_log("Система", "Код для телефона обновлён.")
        if self.cloudflare_tunnel.is_running() and self.cloudflare_tunnel.url and self.github_mobile_token_var.get().strip():
            self.github_mobile_url_var.set(self.cloudflare_tunnel.url)
            self.publish_github_mobile_link(show_token_hint=False)

    def mobile_music_library_snapshot(self) -> list[dict[str, object]]:
        return [
            {
                "id": index,
                "title": track.title,
                "duration_ms": track.duration_ms,
            }
            for index, track in enumerate(self.music_tracks)
        ]

    def mobile_music_visualizer_snapshot(self, position_ms: int) -> dict[str, object]:
        levels: list[float] = []
        if self.music_levels:
            center = int((position_ms / 1000) * ANALYSIS_LEVELS_PER_SECOND)
            half = 42
            for index in range(center - half, center + half):
                if 0 <= index < len(self.music_levels):
                    levels.append(float(self.music_levels[index]))
                else:
                    levels.append(0.0)
        width = max(1, self.music_visualizer_width)
        height = max(1, self.music_visualizer_height)
        pointer = None
        if self.music_visualizer_dragging and self.music_visualizer_pointer:
            pointer = self.music_visualizer_pointer
        elif self.music_visualizer_remote_dragging and self.music_visualizer_remote_pointer:
            if time.monotonic() - self.music_visualizer_remote_last_ripple_at < 0.35:
                pointer = self.music_visualizer_remote_pointer
            else:
                self.music_visualizer_remote_dragging = False
                self.music_visualizer_remote_pointer = None
        return {
            "pulse": float(self.music_level_at(position_ms)),
            "levels": levels,
            "frame_ms": MUSIC_VISUALIZER_FRAME_MS,
            "pointer": (
                {"x": pointer[0] / width, "y": pointer[1] / height}
                if pointer
                else None
            ),
            "ripples": [
                {
                    "x": float(ripple["x"]) / width,
                    "y": float(ripple["y"]) / height,
                    "age": float(ripple["age"]),
                    "life": float(ripple["life"]),
                    "strength": float(ripple["strength"]),
                }
                for ripple in self.music_visualizer_ripples[-18:]
            ],
        }

    def mobile_music_status_snapshot(self) -> dict[str, object]:
        current_index = self.music_current_index
        title = ""
        if current_index is not None and 0 <= current_index < len(self.music_tracks):
            title = self.music_tracks[current_index].title
        position = self.music_player.position_ms() if self.music_player.is_open else 0
        length = self.music_player.length_ms() if self.music_player.is_open else 0
        mode = self.music_player.mode().lower() if self.music_player.is_open else ""
        playing = mode == "playing" and not self.music_player.paused
        state = "Играет" if playing else ("Пауза" if self.music_player.paused or mode == "paused" else "Готово")
        return {
            "current_index": current_index,
            "title": title,
            "state": state,
            "playing": playing,
            "paused": bool(self.music_player.paused),
            "position_ms": position,
            "length_ms": length,
            "position_text": format_time(position),
            "length_text": format_time(length),
            "volume": self.music_volume_value,
            "output_device": self.music_output_device_label_value,
            "output_devices": list(self.music_output_devices.keys()),
            "visualizer": self.mobile_music_visualizer_snapshot(position),
        }

    def mobile_music_play_index(self, index: int) -> None:
        if not (0 <= index < len(self.music_tracks)):
            return
        self.root.after(0, lambda selected=index: self.play_music_index(selected))

    def mobile_music_control(self, action: str) -> None:
        action = action.strip().lower()
        if action in {"toggle", "play_pause", "pause"}:
            self.root.after(0, self.toggle_music_play_pause)
        elif action in {"next", "forward"}:
            self.root.after(0, self.next_music_track)
        elif action in {"previous", "prev", "back"}:
            self.root.after(0, self.previous_music_track)
        elif action == "stop":
            self.root.after(0, self.stop_music)

    def mobile_music_set_volume(self, value: int) -> None:
        value = max(0, min(100, int(value)))

        def apply() -> None:
            self.music_volume_value = value
            if hasattr(self, "music_volume_var"):
                self.music_volume_var.set(value)
            self.music_player.set_volume(value * 10)
            self.draw_music_volume()

        self.root.after(0, apply)

    def mobile_music_seek(self, position_ms: int) -> None:
        position_ms = max(0, int(position_ms))

        def apply() -> None:
            if not self.music_player.is_open:
                return
            length = max(1, self.music_player.length_ms())
            self.music_player.seek(max(0, min(position_ms, length)))
            self.update_music_progress_label()

        self.root.after(0, apply)

    def mobile_music_set_output_device(self, label: str) -> None:
        if label not in self.music_output_devices:
            return

        def apply() -> None:
            self.music_output_device_label_value = label
            self.music_output_device_var.set(label)
            self.render_music_output_device_buttons()
            self.update_music_output_device()

        self.root.after(0, apply)

    def mobile_music_visualizer_interaction(self, action: str, x_ratio: float, y_ratio: float) -> None:
        action = action.strip().lower()
        x_ratio = max(0.0, min(1.0, float(x_ratio)))
        y_ratio = max(0.0, min(1.0, float(y_ratio)))

        def apply() -> None:
            width = max(1, self.music_visualizer_width)
            height = max(1, self.music_visualizer_height)
            x = x_ratio * width
            y = y_ratio * height
            if action == "start":
                self.music_visualizer_remote_dragging = True
                self.music_visualizer_remote_pointer = (x, y)
                self.music_visualizer_remote_last_ripple_at = time.monotonic()
                self.add_music_visualizer_ripple(x, y, strength=1.15, life=48.0)
            elif action == "move":
                self.music_visualizer_remote_dragging = True
                self.music_visualizer_remote_pointer = (x, y)
                now = time.monotonic()
                if now - self.music_visualizer_remote_last_ripple_at > 0.12:
                    self.music_visualizer_remote_last_ripple_at = now
                    self.add_music_visualizer_ripple(x, y, strength=0.42, life=28.0)
            elif action == "pulse":
                now = time.monotonic()
                self.music_visualizer_remote_dragging = False
                self.music_visualizer_remote_pointer = None
                if now - self.music_visualizer_remote_last_ripple_at > 0.08:
                    self.music_visualizer_remote_last_ripple_at = now
                    self.add_music_visualizer_ripple(x, y, strength=0.62, life=24.0)
            elif action == "end":
                self.music_visualizer_remote_dragging = False
                self.music_visualizer_remote_pointer = None
                self.add_music_visualizer_ripple(x, y, strength=0.9, life=38.0)
            elif action == "burst":
                for index in range(4):
                    self.add_music_visualizer_ripple(x, y, strength=1.05 - index * 0.16, life=34.0 + index * 9.0)
            elif action == "clear":
                self.music_visualizer_remote_dragging = False
                self.music_visualizer_remote_pointer = None
                self.music_visualizer_ripples.clear()

        self.root.after(0, apply)

    def music_track_display_parts(self, track: MusicTrack) -> tuple[str, str]:
        title = track.title.strip()
        for separator in (" - ", " — ", " – "):
            if separator in title:
                artist, song = title.split(separator, 1)
                return song.strip() or title, artist.strip() or "Локальный трек"
        return title, "Локальный трек"

    def bind_music_card_clicks(self, widget: tk.Widget, index: int) -> None:
        widget.bind("<Button-1>", lambda _event, selected=index: self.play_music_index(selected))
        for child in widget.winfo_children():
            self.bind_music_card_clicks(child, index)

    def clear_music_library_cards(self) -> None:
        if not hasattr(self, "music_library_frame"):
            return
        for child in self.music_library_frame.winfo_children():
            child.destroy()
        self.music_track_cards.clear()

    def build_music_track_card(self, index: int, track: MusicTrack) -> None:
        selected = index == self.music_current_index or index == self.music_selected_index
        card_bg = self.colors["panel_3"] if selected else self.colors["input"]
        border = self.colors["crimson"] if selected else self.colors["line"]
        card = tk.Frame(
            self.music_library_frame,
            bg=card_bg,
            highlightbackground=border,
            highlightthickness=1,
            cursor="hand2",
        )
        card.grid(row=index, column=0, sticky="ew", pady=(0, 8))
        card.grid_columnconfigure(1, weight=1)
        self.music_library_frame.grid_columnconfigure(0, weight=1)

        number = tk.Label(
            card,
            text=f"{index + 1:02}",
            fg=self.colors["gold"],
            bg=card_bg,
            width=4,
            font=("Segoe UI", 11, "bold"),
        )
        number.grid(row=0, column=0, rowspan=2, sticky="nsw", padx=(12, 10), pady=10)

        song, artist = self.music_track_display_parts(track)
        title = tk.Label(
            card,
            text=song,
            fg=self.colors["text"],
            bg=card_bg,
            anchor="w",
            justify=tk.LEFT,
            wraplength=260,
            font=("Segoe UI", 10, "bold"),
        )
        title.grid(row=0, column=1, sticky="ew", pady=(10, 0))

        meta = tk.Label(
            card,
            text=artist,
            fg=self.colors["muted"],
            bg=card_bg,
            anchor="w",
            justify=tk.LEFT,
            wraplength=240,
            font=("Segoe UI", 8),
        )
        meta.grid(row=1, column=1, sticky="ew", pady=(2, 10))

        duration_text = format_time(track.duration_ms) if track.duration_ms else "--:--"
        duration_bg = self.colors["gold_2"] if selected else self.colors["panel_3"]
        duration_fg = self.colors["panel"] if selected else self.colors["gold"]
        duration = tk.Label(
            card,
            text=duration_text,
            fg=duration_fg,
            bg=duration_bg,
            padx=8,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        )
        duration.grid(row=0, column=2, rowspan=2, sticky="e", padx=12)

        self.bind_music_card_clicks(card, index)
        self.music_track_cards.append(card)

    def refresh_music_library_cards(self) -> None:
        if not hasattr(self, "music_library_frame"):
            return
        self.clear_music_library_cards()
        if not self.music_tracks:
            empty = tk.Label(
                self.music_library_frame,
                text="Музыка не найдена.\nВыберите папку или скачайте треки.",
                fg=self.colors["muted"],
                bg=self.colors["soft"],
                justify=tk.CENTER,
                font=("Segoe UI", 10, "bold"),
            )
            empty.grid(row=0, column=0, sticky="ew", padx=14, pady=24)
            return
        for index, track in enumerate(self.music_tracks):
            self.build_music_track_card(index, track)
        self.music_library_canvas.configure(scrollregion=self.music_library_canvas.bbox("all"))

    def load_music_library(self, roots: list[str] | None = None) -> None:
        self.music_tracks = list_music_tracks(roots)
        self.refresh_music_library_cards()
        if not self.music_tracks:
            self.music_now_label.config(text="Библиотека пуста.")
            return

        if self.music_current_index is None:
            self.music_now_label.config(text=f"Выберите трек из {len(self.music_tracks)} найденных.")

    def choose_music_folder(self) -> None:
        folder = filedialog.askdirectory(title="Выберите папку с музыкой")
        if not folder:
            return
        self.load_music_library([folder])
        self.write_log("Система", f"Музыкальная папка: {folder}")

    def delete_selected_music_track(self) -> None:
        index = self.selected_music_index()
        if index is None or not (0 <= index < len(self.music_tracks)):
            self.music_now_label.config(text="Выберите трек для удаления.")
            return
        track = self.music_tracks[index]
        if not os.path.isfile(track.path):
            self.music_now_label.config(text="Файл уже не найден.")
            self.load_music_library()
            return
        if not messagebox.askyesno("Удалить трек", f"Удалить файл?\n\n{track.title}\n{track.path}"):
            return

        was_current = self.music_current_index == index
        try:
            if was_current:
                self.stop_music()
                self.music_player.close()
            os.remove(track.path)
        except OSError as exc:
            self.music_now_label.config(text=f"Не смог удалить: {exc}")
            self.write_log("Ошибка", f"Удаление трека: {exc}")
            return

        if self.music_current_index is not None:
            if was_current:
                self.music_current_index = None
                self.music_selected_index = None
            elif self.music_current_index > index:
                self.music_current_index -= 1
        if self.music_selected_index is not None:
            if self.music_selected_index == index:
                self.music_selected_index = None
            elif self.music_selected_index > index:
                self.music_selected_index -= 1
        self.write_log("Система", f"Удалён трек: {track.title}")
        self.music_now_label.config(text=f"Удалён: {track.title}")
        self.load_music_library()

    def music_download_dir(self) -> str:
        roots = default_music_roots()
        base = roots[0] if roots else os.path.join(os.path.expanduser("~"), "Music")
        return os.path.join(base, "Holy Hub Downloads")

    def telegram_desktop_path(self) -> str:
        home = os.path.expanduser("~")
        app_data = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
        candidates = [
            os.path.join(app_data, "Telegram Desktop", "Telegram.exe"),
            os.path.join(home, "Desktop", "Telegram.lnk"),
            os.path.join(home, "AppData", "Roaming", "Microsoft", "Windows", "Start Menu", "Programs", "Telegram Desktop", "Telegram.lnk"),
            "Telegram.exe",
        ]
        for candidate in candidates:
            expanded = os.path.expandvars(candidate)
            if os.path.exists(expanded) or candidate == "Telegram.exe":
                return expanded
        return ""

    def open_music_telegram_bot_search(self, query: str) -> None:
        url = f"tg://resolve?domain={MUSIC_TELEGRAM_BOT}"
        self.root.clipboard_clear()
        self.root.clipboard_append(query)
        self.root.update()

        telegram_path = self.telegram_desktop_path()
        try:
            if telegram_path and telegram_path.lower().endswith(".exe") and os.path.isabs(telegram_path):
                subprocess.Popen(
                    [telegram_path, url],
                    shell=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            elif telegram_path:
                os.startfile(telegram_path)  # type: ignore[attr-defined]
                self.root.after(700, lambda: os.startfile(url))  # type: ignore[attr-defined]
            else:
                os.startfile(url)  # type: ignore[attr-defined]
        except OSError as exc:
            self.online_music_status_label.config(text=f"Не смог открыть Telegram Desktop: {exc}")
            return

        self.online_music_status_label.config(
            text=f"Открыл @{MUSIC_TELEGRAM_BOT} в Telegram Desktop. Запрос «{query}» уже в буфере, вставьте его в чат."
        )
        self.write_log("Система", f"Музыкальный поиск в Telegram: @{MUSIC_TELEGRAM_BOT}, запрос: {query}")

    def search_online_music_ui(self) -> None:
        query = self.online_music_query_var.get().strip()
        if not query:
            self.online_music_status_label.config(text="Введите название трека, автора или жанр.")
            return

        source_label = self.online_music_source_var.get()
        source = self.online_music_source_by_label.get(source_label, "archive_audio")
        if source == "telegram_bot":
            self.open_music_telegram_bot_search(query)
            return
        if source == "youtube":
            self.online_music_status_label.config(text="Ищу YouTube через API. Если ключ не задан, открою поиск в браузере.")
        self.online_music_status_label.config(text=f"Ищу в источнике: {source_label}...")
        self.online_music_results_listbox.delete(0, tk.END)
        self.online_music_results.clear()
        self.begin_background_work("Ищу медиа")

        def worker() -> None:
            try:
                results = search_online_music(query, source=source)
                self.root.after(0, lambda found=results: self.show_online_music_results(found))
            except Exception as exc:  # pylint: disable=broad-except
                if source == "youtube":
                    self.root.after(0, lambda error=exc: self.open_youtube_search_fallback(query, error))
                else:
                    self.root.after(0, lambda error=exc: self.online_music_status_label.config(text=f"Ошибка поиска: {error}"))
            finally:
                self.root.after(0, self.finish_background_work)

        threading.Thread(target=worker, daemon=True).start()

    def show_online_music_results(self, results: list[OnlineMusicResult]) -> None:
        self.online_music_results = results
        self.online_music_results_listbox.delete(0, tk.END)
        if not results:
            self.online_music_status_label.config(text="Ничего не нашёл. Попробуйте другой запрос.")
            return
        for index, result in enumerate(results, start=1):
            creator = f"{result.creator} - " if result.creator else ""
            extension = os.path.splitext(result.file_name)[1].lower() or result.media_type
            self.online_music_results_listbox.insert(tk.END, f"{index}. [{result.source}] {creator}{result.title} ({extension})")
        action = "«Получить» откроет выбранное видео" if all(result.media_type == "youtube" for result in results) else "Выберите строку и нажмите «Получить»"
        self.online_music_status_label.config(text=f"Найдено: {len(results)}. {action}.")

    def open_youtube_search_fallback(self, query: str, error: Exception) -> None:
        url = youtube_search_page_url(query)
        webbrowser.open(url)
        self.online_music_status_label.config(
            text=f"YouTube API недоступен: {error}. Открыл поиск YouTube в браузере."
        )
        self.write_log("Система", f"YouTube поиск открыт в браузере: {url}")

    def selected_online_music_result(self) -> OnlineMusicResult | None:
        selection = self.online_music_results_listbox.curselection()
        if not selection:
            return None
        index = int(selection[0])
        if 0 <= index < len(self.online_music_results):
            return self.online_music_results[index]
        return None

    def download_selected_online_track(self) -> None:
        result = self.selected_online_music_result()
        if not result:
            self.online_music_status_label.config(text="Выберите результат поиска.")
            return
        if result.media_type == "youtube":
            webbrowser.open(result.details_url)
            self.online_music_status_label.config(text=f"Открыл YouTube: {result.title}")
            self.write_log("Система", f"YouTube: {result.details_url}")
            return

        destination = self.music_download_dir()
        self.online_music_status_label.config(text=f"Скачиваю: {result.title}")
        self.begin_background_work("Скачиваю медиа")

        def worker() -> None:
            try:
                path = download_online_music(result, destination)
                self.root.after(0, lambda saved=path: self.finish_music_download(saved))
            except Exception as exc:  # pylint: disable=broad-except
                self.root.after(0, lambda error=exc: self.online_music_status_label.config(text=f"Ошибка скачивания: {error}"))
            finally:
                self.root.after(0, self.finish_background_work)

        threading.Thread(target=worker, daemon=True).start()

    def finish_music_download(self, path: str) -> None:
        self.online_music_status_label.config(text=f"Скачано: {path}")
        self.write_log("Система", f"Скачан медиафайл: {path}")
        self.load_music_library()

    def selected_music_index(self) -> int | None:
        if not self.music_tracks:
            return None
        if self.music_selected_index is not None and 0 <= self.music_selected_index < len(self.music_tracks):
            return self.music_selected_index
        if self.music_current_index is not None and 0 <= self.music_current_index < len(self.music_tracks):
            return self.music_current_index
        return self.music_current_index if self.music_current_index is not None else 0

    def play_music_track_from_click(self, event) -> None:  # type: ignore[no-untyped-def]
        return

    def play_music_index(self, index: int) -> None:
        if not (0 <= index < len(self.music_tracks)):
            return
        self.music_selected_index = index
        track = self.music_tracks[index]
        try:
            self.music_player.play(track.path)
            self.music_player.set_volume(self.music_volume_var.get() * 10)
            self.start_music_level_analysis(self.music_player.playback_path or track.path)
        except Exception as exc:  # pylint: disable=broad-except
            self.music_now_label.config(text=f"Не смог проиграть: {track.title}. {exc}")
            self.write_log("Ошибка", f"Музыка: {exc}")
            return

        self.music_current_index = index
        self.refresh_music_library_cards()
        converted_note = " (подготовлено для Windows)" if self.music_player.used_transcoded_copy else ""
        self.music_now_label.config(text=f"Сейчас играет: {track.title}{converted_note}")
        self.music_state_label.config(text="Играет")
        self.update_music_play_pause_button()
        self.write_log("Система", f"Играет: {track.title}")
        self.schedule_music_status_update()

    def play_selected_music_track(self) -> None:
        index = self.selected_music_index()
        if index is None:
            self.music_now_label.config(text="Выберите трек.")
            return
        self.play_music_index(index)

    def toggle_music_play_pause(self) -> None:
        if not self.music_player.is_open:
            self.play_selected_music_track()
            return
        if self.music_player.paused or self.music_player.mode().lower() == "paused":
            self.music_player.resume()
            self.music_state_label.config(text="Играет")
        else:
            self.music_player.pause()
            self.music_state_label.config(text="Пауза")
        self.update_music_play_pause_button()

    def update_music_play_pause_button(self) -> None:
        if not hasattr(self, "music_play_pause_button"):
            return
        if self.music_player.is_open and not self.music_player.paused and self.music_player.mode().lower() == "playing":
            self.music_play_pause_button.config(text="Пауза")
        else:
            self.music_play_pause_button.config(text="Play")

    def pause_or_resume_music(self) -> None:
        if not self.music_player.is_open:
            return
        if self.music_player.paused:
            self.music_player.resume()
            self.music_state_label.config(text="Играет")
        else:
            self.music_player.pause()
            self.music_state_label.config(text="Пауза")
        self.update_music_play_pause_button()

    def stop_music(self) -> None:
        self.music_player.stop()
        self.music_state_label.config(text="Остановлено")
        self.update_music_play_pause_button()
        self.update_music_progress_label()

    def next_music_track(self) -> None:
        if not self.music_tracks:
            return
        current = self.music_current_index if self.music_current_index is not None else -1
        self.play_music_index((current + 1) % len(self.music_tracks))

    def previous_music_track(self) -> None:
        if not self.music_tracks:
            return
        current = self.music_current_index if self.music_current_index is not None else 0
        self.play_music_index((current - 1) % len(self.music_tracks))

    def refresh_music_output_devices(self) -> None:
        preferred_specs = (
            ("Наушники", (("fifine", "headset"), ("fifine", "науш"), ("fifine",))),
            ("Колонки", (("high definition", "динамики"), ("high definition", "speakers"))),
        )
        devices: dict[str, int | None] = {}
        candidates: list[tuple[int, str, str]] = []
        try:
            for index, device in enumerate(sd.query_devices()):
                if int(device.get("max_output_channels", 0)) <= 0:
                    continue
                name = str(device.get("name", f"Устройство {index}"))
                candidates.append((index, name, name.casefold()))
        except Exception as exc:  # pylint: disable=broad-except
            self.write_log("Ошибка", f"Не смог получить устройства вывода: {exc}")

        for label, alternatives in preferred_specs:
            for index, _name, lowered_name in candidates:
                if any(all(needle in lowered_name for needle in needles) for needles in alternatives):
                    devices[label] = index
                    break

        if not devices:
            devices["Системное"] = None

        current = self.music_output_device_var.get()
        self.music_output_devices = devices
        if current not in devices:
            current = next(iter(devices))
            self.music_output_device_var.set(current)
        self.music_output_device_label_value = current
        self.render_music_output_device_buttons()
        self.update_music_output_device(restart=False)

    def render_music_output_device_buttons(self) -> None:
        if not hasattr(self, "music_output_device_buttons_frame"):
            return
        for child in self.music_output_device_buttons_frame.winfo_children():
            child.destroy()
        self.music_output_device_buttons.clear()
        for column, label in enumerate(self.music_output_devices.keys()):
            active = label == self.music_output_device_var.get()
            button = tk.Button(
                self.music_output_device_buttons_frame,
                text=label,
                command=lambda value=label: self.select_music_output_device(value),
                bg=self.colors["crimson"] if active else self.colors["soft"],
                fg=self.colors["text"] if active else self.colors["muted"],
                activebackground=self.colors["crimson_hot"] if active else self.colors["panel_3"],
                activeforeground=self.colors["text"],
                relief=tk.FLAT,
                bd=0,
                padx=14,
                pady=8,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            )
            button.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
            self.music_output_device_buttons[label] = button

    def select_music_output_device(self, label: str) -> None:
        if label not in self.music_output_devices:
            return
        self.music_output_device_var.set(label)
        self.music_output_device_label_value = label
        self.render_music_output_device_buttons()
        self.update_music_output_device()

    def update_music_output_device(self, restart: bool = True) -> None:
        label = self.music_output_device_var.get()
        self.music_output_device_label_value = label
        device_id = self.music_output_devices.get(label)
        if device_id is not None:
            device_id = int(device_id)
        if self.music_player.output_device_id == device_id:
            return

        was_open = self.music_player.is_open
        was_paused = self.music_player.paused
        current_path = self.music_player.current_path
        position = self.music_player.position_ms()
        self.music_player.set_output_device(device_id)

        if not restart or not was_open or not current_path:
            return
        try:
            self.music_player.play(current_path)
            self.music_player.set_volume(self.music_volume_var.get() * 10)
            self.music_player.seek(position)
            if was_paused:
                self.music_player.pause()
            self.start_music_level_analysis(self.music_player.playback_path or current_path)
            self.music_state_label.config(text="Пауза" if was_paused else "Играет")
            self.update_music_play_pause_button()
        except Exception as exc:  # pylint: disable=broad-except
            self.music_state_label.config(text=f"Не смог переключить вывод: {exc}")
            self.write_log("Ошибка", f"Вывод музыки: {exc}")

    def update_music_volume(self) -> None:
        self.music_volume_value = self.music_volume_var.get()
        self.music_player.set_volume(self.music_volume_var.get() * 10)
        self.draw_music_volume()

    def start_music_level_analysis(self, path: str) -> None:
        self.music_levels = []
        self.music_levels_path = path
        self.music_levels_loading = True

        def worker() -> None:
            try:
                levels = analyze_audio_levels(path)
            except Exception as exc:  # pylint: disable=broad-except
                self.root.after(0, lambda error=exc: self.finish_music_level_analysis(path, [], error))
                return
            self.root.after(0, lambda found=levels: self.finish_music_level_analysis(path, found, None))

        threading.Thread(target=worker, daemon=True).start()

    def finish_music_level_analysis(self, path: str, levels: list[float], error: Exception | None) -> None:
        if path != self.music_levels_path:
            return
        self.music_levels_loading = False
        self.music_levels = levels
        if error:
            self.write_log("Ошибка", f"Анализ аудио: {error}")
        self.draw_music_timeline()

    def music_level_at(self, position_ms: int, offset: int = 0) -> float:
        if not self.music_levels:
            return 0.0
        index = int((position_ms / 1000) * ANALYSIS_LEVELS_PER_SECOND) + offset
        if index < 0 or index >= len(self.music_levels):
            return 0.0
        return self.music_levels[index]

    def draw_music_timeline(self) -> None:
        if not hasattr(self, "music_timeline"):
            return
        canvas = self.music_timeline
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        canvas.delete("all")
        padding = 14
        y = height // 2 + 5
        x1 = padding
        x2 = max(padding + 1, width - padding)
        length = max(1, self.music_player.length_ms())
        position = self.music_seek_var.get() if self.music_is_seeking else self.music_player.position_ms()
        ratio = max(0.0, min(1.0, position / length))
        thumb_x = x1 + (x2 - x1) * ratio

        if self.music_levels:
            visible_levels = max(24, min(120, width // 5))
            step = max(1, len(self.music_levels) // visible_levels)
            bar_gap = (x2 - x1) / visible_levels
            for index in range(visible_levels):
                level = self.music_levels[min(len(self.music_levels) - 1, index * step)]
                x = x1 + index * bar_gap
                bar_height = 3 + level * 15
                color = self.colors["line"] if x > thumb_x else self.colors["gold"]
                canvas.create_line(x, y - bar_height, x, y + bar_height, fill=color, width=2)

        canvas.create_line(x1, y, x2, y, fill=self.colors["line"], width=7, capstyle=tk.ROUND)
        canvas.create_line(x1, y, thumb_x, y, fill=self.colors["gold_2"], width=7, capstyle=tk.ROUND)
        canvas.create_oval(thumb_x - 8, y - 8, thumb_x + 8, y + 8, fill=self.colors["text"], outline=self.colors["gold"], width=2)

        if self.music_levels_loading:
            canvas.create_text(x2, 8, text="анализирую звук", fill=self.colors["dim"], anchor="e", font=("Segoe UI", 8, "bold"))

    def timeline_position_from_event(self, event) -> int:  # type: ignore[no-untyped-def]
        width = max(1, self.music_timeline.winfo_width())
        padding = 14
        usable = max(1, width - padding * 2)
        ratio = max(0.0, min(1.0, (event.x - padding) / usable))
        return int(max(1, self.music_player.length_ms()) * ratio)

    def start_music_seek(self, event=None) -> None:  # type: ignore[no-untyped-def]
        self.music_is_seeking = True
        if event is not None:
            self.music_seek_var.set(self.timeline_position_from_event(event))
            self.update_music_seek_preview()

    def drag_music_seek(self, event) -> None:  # type: ignore[no-untyped-def]
        if not self.music_is_seeking:
            return
        self.music_seek_var.set(self.timeline_position_from_event(event))
        self.update_music_seek_preview()

    def finish_music_seek(self, event=None) -> None:  # type: ignore[no-untyped-def]
        if not self.music_player.is_open:
            self.music_is_seeking = False
            return
        if event is not None:
            self.music_seek_var.set(self.timeline_position_from_event(event))
        self.music_player.seek(self.music_seek_var.get())
        self.music_is_seeking = False
        self.update_music_progress_label()

    def update_music_seek_preview(self) -> None:
        if not self.music_is_seeking:
            return
        length = self.music_player.length_ms()
        self.music_progress_label.config(text=f"{format_time(self.music_seek_var.get())} / {format_time(length)}")
        self.draw_music_timeline()

    def draw_music_volume(self) -> None:
        if not hasattr(self, "music_volume_canvas"):
            return
        canvas = self.music_volume_canvas
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        canvas.delete("all")
        padding = 10
        y = height // 2
        x1 = padding
        x2 = max(padding + 1, width - padding)
        ratio = max(0.0, min(1.0, self.music_volume_var.get() / 100))
        thumb_x = x1 + (x2 - x1) * ratio
        canvas.create_line(x1, y, x2, y, fill=self.colors["line"], width=6, capstyle=tk.ROUND)
        canvas.create_line(x1, y, thumb_x, y, fill=self.colors["crimson_hot"], width=6, capstyle=tk.ROUND)
        canvas.create_oval(thumb_x - 6, y - 6, thumb_x + 6, y + 6, fill=self.colors["gold_2"], outline="")

    def update_music_volume_from_event(self, event) -> None:  # type: ignore[no-untyped-def]
        width = max(1, self.music_volume_canvas.winfo_width())
        padding = 10
        usable = max(1, width - padding * 2)
        ratio = max(0.0, min(1.0, (event.x - padding) / usable))
        self.music_volume_var.set(int(ratio * 100))
        self.update_music_volume()

    def update_music_progress_label(self) -> None:
        position = self.music_player.position_ms()
        length = self.music_player.length_ms()
        self.music_progress_label.config(text=f"{format_time(position)} / {format_time(length)}")
        if not self.music_is_seeking:
            self.music_seek_var.set(max(0, min(position, max(1, length))))
        self.draw_music_timeline()

    def schedule_music_status_update(self) -> None:
        if self.music_update_after_id:
            self.root.after_cancel(self.music_update_after_id)
        self.music_update_after_id = self.root.after(300, self.update_music_status)

    def update_music_status(self) -> None:
        self.music_update_after_id = None
        if self.music_player.is_open:
            self.update_music_progress_label()
            mode = self.music_player.mode().lower()
            self.music_player.paused = mode == "paused"
            self.update_music_play_pause_button()
            if mode == "stopped" and self.music_current_index is not None:
                length = self.music_player.length_ms()
                position = self.music_player.position_ms()
                if length > 0 and position >= max(0, length - 1500):
                    self.next_music_track()
                    return
        self.schedule_music_status_update()

    def schedule_music_visualizer_update(self) -> None:
        if self.music_visualizer_after_id:
            self.root.after_cancel(self.music_visualizer_after_id)
        self.music_visualizer_after_id = self.root.after(MUSIC_VISUALIZER_FRAME_MS, self.update_music_visualizer)

    def add_music_visualizer_ripple(self, x: float, y: float, strength: float = 1.0, life: float = 42.0) -> None:
        self.music_visualizer_ripples.append(
            {
                "x": float(x),
                "y": float(y),
                "age": 0.0,
                "life": float(life),
                "strength": float(strength),
            }
        )
        self.music_visualizer_ripples = self.music_visualizer_ripples[-20:]

    def start_music_visualizer_interaction(self, event) -> None:  # type: ignore[no-untyped-def]
        self.music_visualizer_dragging = True
        self.music_visualizer_pointer = (float(event.x), float(event.y))
        self.music_visualizer_last_ripple_at = time.monotonic()
        self.add_music_visualizer_ripple(event.x, event.y, strength=1.15, life=48.0)

    def drag_music_visualizer_interaction(self, event) -> None:  # type: ignore[no-untyped-def]
        self.music_visualizer_pointer = (float(event.x), float(event.y))
        now = time.monotonic()
        if now - self.music_visualizer_last_ripple_at > 0.12:
            self.music_visualizer_last_ripple_at = now
            self.add_music_visualizer_ripple(event.x, event.y, strength=0.42, life=28.0)

    def finish_music_visualizer_interaction(self, event) -> None:  # type: ignore[no-untyped-def]
        self.music_visualizer_dragging = False
        self.music_visualizer_pointer = None
        self.add_music_visualizer_ripple(event.x, event.y, strength=0.9, life=38.0)

    def burst_music_visualizer(self, event) -> None:  # type: ignore[no-untyped-def]
        for index in range(4):
            self.add_music_visualizer_ripple(
                event.x,
                event.y,
                strength=1.05 - index * 0.16,
                life=34.0 + index * 9.0,
            )

    def clear_music_visualizer_interactions(self, _event=None) -> None:  # type: ignore[no-untyped-def]
        self.music_visualizer_dragging = False
        self.music_visualizer_pointer = None
        self.music_visualizer_remote_dragging = False
        self.music_visualizer_remote_pointer = None
        self.music_visualizer_ripples.clear()

    def advance_music_visualizer_ripples(self) -> None:
        active_ripples: list[dict[str, float]] = []
        for ripple in self.music_visualizer_ripples:
            ripple["age"] += 1.0
            if ripple["age"] < ripple["life"]:
                active_ripples.append(ripple)
        self.music_visualizer_ripples = active_ripples

    def update_music_visualizer(self) -> None:
        self.music_visualizer_after_id = None
        canvas = self.music_visualizer
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        self.music_visualizer_width = width
        self.music_visualizer_height = height
        canvas.delete("all")

        mode = self.music_player.mode().lower() if self.music_player.is_open else ""
        active = mode == "playing" and not self.music_player.paused
        self.music_visualizer_step += 1
        self.advance_music_visualizer_ripples()
        if self.music_visualizer_remote_dragging and time.monotonic() - self.music_visualizer_remote_last_ripple_at > 0.35:
            self.music_visualizer_remote_dragging = False
            self.music_visualizer_remote_pointer = None
        center = height / 2
        padding = 18
        position = self.music_player.position_ms()
        current_level = self.music_level_at(position)
        if active and not self.music_levels:
            current_level = 0.08
        pointer = self.music_visualizer_pointer if self.music_visualizer_dragging else None
        if pointer is None and self.music_visualizer_remote_dragging:
            pointer = self.music_visualizer_remote_pointer
        pointer_x = max(padding, min(width - padding, pointer[0])) if pointer else 0.0
        pointer_y = max(18, min(height - 18, pointer[1])) if pointer else 0.0

        canvas.create_rectangle(0, 0, width, height, fill=self.colors["input"], outline="")
        for offset, color in ((0, self.colors["panel"]), (20, self.colors["panel_2"]), (-20, self.colors["panel_2"])):
            canvas.create_line(padding, center + offset, width - padding, center + offset, fill=color, width=1)

        interaction_pulse = min(0.34, len(self.music_visualizer_ripples) * 0.025 + (0.16 if pointer else 0.0))
        pulse = max(current_level if active else 0.04, interaction_pulse)
        orb_width = 92 + pulse * 170
        orb_height = 32 + pulse * 68
        canvas.create_oval(
            width / 2 - orb_width * 2.2,
            center - orb_height,
            width / 2 + orb_width * 2.2,
            center + orb_height,
            fill=self.colors["soft"] if active else self.colors["panel"],
            outline="",
        )
        canvas.create_oval(
            width / 2 - orb_width,
            center - orb_height * 0.65,
            width / 2 + orb_width,
            center + orb_height * 0.65,
            fill=self.colors["panel_3"] if active else self.colors["panel_2"],
            outline="",
        )

        slices = max(54, min(120, width // 7))
        center_index = int((position / 1000) * ANALYSIS_LEVELS_PER_SECOND)
        upper: list[float] = []
        lower: list[float] = []
        spark_points: list[tuple[float, float, float]] = []

        for index in range(slices):
            offset = index - slices // 2
            if self.music_levels:
                level_index = center_index + offset
                level = self.music_levels[level_index] if 0 <= level_index < len(self.music_levels) else 0.0
            elif active:
                level = 0.06 + 0.03 * math.sin(self.music_visualizer_step * 0.16 + index * 0.65)
            else:
                level = 0.025

            distance = abs(offset) / max(1, slices // 2)
            focus = 1.0 - distance * 0.36
            level = max(0.0, min(1.0, level * focus))
            x = padding + index * ((width - padding * 2) / max(1, slices - 1))

            interaction = 0.0
            if pointer:
                pointer_distance = abs(x - pointer_x)
                pointer_radius = max(90.0, width * 0.18)
                pull = max(0.0, 1.0 - pointer_distance / pointer_radius)
                interaction += pull * (0.35 + pulse * 0.9)

            for ripple in self.music_visualizer_ripples:
                age = ripple["age"]
                life = max(1.0, ripple["life"])
                ripple_radius = age * 8.5
                ring_width = 28.0 + ripple["strength"] * 16.0
                ring = max(0.0, 1.0 - abs(abs(x - ripple["x"]) - ripple_radius) / ring_width)
                interaction += ring * ripple["strength"] * max(0.0, 1.0 - age / life) * 0.55

            ripple = math.sin(index * 0.42 + self.music_visualizer_step * 0.08) * 4
            height_boost = 10 + level * (height * 0.43) + interaction * (height * 0.26)
            upper_y = center - height_boost - ripple
            lower_y = center + height_boost * 0.72 + ripple
            if pointer:
                pull_y = max(0.0, 1.0 - abs(x - pointer_x) / max(90.0, width * 0.2))
                upper_y += (pointer_y - upper_y) * pull_y * 0.62
                lower_y += (pointer_y - lower_y) * pull_y * 0.36
            upper.extend([x, upper_y])
            lower[:0] = [x, lower_y]
            spark_energy = max(level, interaction)
            if spark_energy > 0.45 and index % 5 == 0:
                spark_points.append((x, upper_y, spark_energy))

        if len(upper) >= 4:
            fill_points = upper + lower
            canvas.create_polygon(*fill_points, fill=self.colors["crimson"], outline="")
            canvas.create_line(*upper, fill=self.colors["gold_2"], width=3, smooth=True)
            canvas.create_line(*lower, fill=self.colors["crimson_hot"], width=2, smooth=True)
            canvas.create_line(*upper, fill=self.colors["text"], width=1, smooth=True)

        for x, y, level in spark_points[:18]:
            radius = 1.5 + level * 3
            canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=self.colors["gold_2"], outline="")

        for ripple in self.music_visualizer_ripples:
            age = ripple["age"]
            life = max(1.0, ripple["life"])
            fade = max(0.0, 1.0 - age / life)
            radius = 8 + age * 8.5
            width_boost = max(1, int(1 + ripple["strength"] * fade * 3))
            outline = self.colors["gold_2"] if fade > 0.45 else self.colors["gold"]
            canvas.create_oval(
                ripple["x"] - radius,
                ripple["y"] - radius,
                ripple["x"] + radius,
                ripple["y"] + radius,
                outline=outline,
                width=width_boost,
            )

        if pointer:
            magnet_radius = 34 + pulse * 74
            canvas.create_oval(
                pointer_x - magnet_radius,
                pointer_y - magnet_radius,
                pointer_x + magnet_radius,
                pointer_y + magnet_radius,
                outline=self.colors["gold_2"],
                width=2,
            )
            canvas.create_oval(
                pointer_x - 5,
                pointer_y - 5,
                pointer_x + 5,
                pointer_y + 5,
                fill=self.colors["text"],
                outline=self.colors["gold"],
                width=2,
            )

        meter_width = max(80, width * 0.34)
        meter_x1 = width / 2 - meter_width / 2
        meter_x2 = width / 2 + meter_width / 2
        meter_y = height - 22
        canvas.create_line(meter_x1, meter_y, meter_x2, meter_y, fill=self.colors["line"], width=6, capstyle=tk.ROUND)
        canvas.create_line(meter_x1, meter_y, meter_x1 + meter_width * pulse, meter_y, fill=self.colors["gold"], width=6, capstyle=tk.ROUND)

        if self.music_levels_loading:
            canvas.create_text(
                width // 2,
                height // 2,
                text="анализирую звук",
                fill=self.colors["muted"],
                font=("Segoe UI", 10, "bold"),
            )
        elif not active:
            canvas.create_text(
                width // 2,
                height // 2,
                text="кликни и потяни волну",
                fill=self.colors["dim"],
                font=("Segoe UI", 10, "bold"),
            )
        self.schedule_music_visualizer_update()

    def create_zapret_frame(self) -> tk.Frame:
        frame = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        _canvas, content = self.create_scrollable_area(frame, self.colors["panel_2"])
        content.grid_columnconfigure(0, weight=1)

        header = tk.Frame(content, bg=self.colors["panel_2"])
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 12))
        header.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            header,
            text="Zapret",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 20, "bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        subtitle = tk.Label(
            header,
            text="Установка и удаление стратегий Flowseal zapret-discord-youtube",
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 10),
        )
        subtitle.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.zapret_status_label = tk.Label(
            content,
            text="Статус ещё не загружен.",
            fg=self.colors["muted"],
            bg=self.colors["panel_3"],
            wraplength=760,
            justify=tk.LEFT,
            padx=14,
            pady=12,
            font=("Segoe UI", 10),
        )
        self.zapret_status_label.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 14))

        controls = tk.Frame(content, bg=self.colors["panel_2"])
        controls.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))
        controls.grid_columnconfigure(1, weight=1)

        strategy_label = tk.Label(
            controls,
            text="Стратегия",
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 10, "bold"),
        )
        strategy_label.grid(row=0, column=0, sticky="w", padx=(0, 12), pady=(0, 10))

        self.zapret_strategy_var = tk.StringVar()
        self.zapret_strategy_combo = ttk.Combobox(
            controls,
            textvariable=self.zapret_strategy_var,
            values=[],
            state="readonly",
            font=("Segoe UI", 10),
            style="Modern.TCombobox",
        )
        self.zapret_strategy_combo.grid(row=0, column=1, sticky="ew", pady=(0, 10))

        actions = tk.Frame(content, bg=self.colors["panel_2"])
        actions.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 14))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)
        actions.grid_columnconfigure(2, weight=1)

        install_btn = ttk.Button(actions, text="Установить стратегию", style="Accent.TButton", command=self.install_zapret_strategy)
        install_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        remove_btn = ttk.Button(actions, text="Удалить службы", style="Ghost.TButton", command=self.remove_zapret_services)
        remove_btn.grid(row=0, column=1, sticky="ew", padx=8)

        refresh_btn = ttk.Button(actions, text="Обновить статус", style="Settings.TButton", command=self.refresh_zapret_status)
        refresh_btn.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        utility_actions = tk.Frame(content, bg=self.colors["panel_2"])
        utility_actions.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 14))

        ttk.Button(utility_actions, text="Открыть папку 8800", style="Ghost.TButton", command=self.open_zapret_folder).pack(side=tk.LEFT)

        self.zapret_log = tk.Text(
            content,
            height=8,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Consolas", 10),
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["gold_2"],
            relief=tk.FLAT,
            padx=12,
            pady=12,
            bd=0,
        )
        self.zapret_log.grid(row=5, column=0, sticky="ew", padx=18, pady=(0, 18))

        self.load_zapret_strategies()
        self.refresh_zapret_status()
        return frame

    def write_zapret_log(self, text: str) -> None:
        self.zapret_log.configure(state=tk.NORMAL)
        self.zapret_log.insert(tk.END, f"{text}\n")
        self.zapret_log.see(tk.END)
        self.zapret_log.configure(state=tk.DISABLED)

    def load_zapret_strategies(self) -> None:
        self.zapret_root = find_zapret_root()
        self.zapret_strategies = list_strategies(self.zapret_root)
        self.zapret_strategy_map = {
            f"{strategy.index}. {strategy.display_name}": strategy
            for strategy in self.zapret_strategies
        }
        labels = list(self.zapret_strategy_map.keys())
        self.zapret_strategy_combo.config(values=labels)
        default_strategy = get_default_strategy(self.zapret_strategies)
        if default_strategy:
            self.zapret_strategy_var.set(f"{default_strategy.index}. {default_strategy.display_name}")
        elif labels:
            self.zapret_strategy_var.set(labels[0])
        else:
            self.zapret_strategy_var.set("")
            self.write_zapret_log("Не нашёл стратегии .bat в папке 8800.")

    def refresh_zapret_status(self) -> None:
        status = get_status(self.zapret_root)
        root_text = status.root or "не найдена"
        strategy_text = status.installed_strategy or "не установлена"
        process_text = "запущен" if status.process_running else "не запущен"
        self.zapret_status_label.config(
            text=(
                f"Папка: {root_text}\n"
                f"Служба zapret: {status.service_state}\n"
                f"WinDivert: {status.windivert_state}\n"
                f"winws.exe: {process_text}\n"
                f"Текущая стратегия: {strategy_text}"
            )
        )

    def install_zapret_strategy(self) -> None:
        selected = self.zapret_strategy_var.get()
        strategy = self.zapret_strategy_map.get(selected)
        if not strategy:
            self.write_zapret_log("Выберите стратегию перед установкой.")
            return
        message = install_strategy(strategy, self.zapret_root)
        self.write_zapret_log(message)
        self.write_log("Система", message)
        self.root.after(3000, self.refresh_zapret_status)

    def remove_zapret_services(self) -> None:
        message = remove_services(self.zapret_root)
        self.write_zapret_log(message)
        self.write_log("Система", message)
        self.root.after(3000, self.refresh_zapret_status)

    def open_zapret_folder(self) -> None:
        if not self.zapret_root:
            self.write_zapret_log("Папка 8800 не найдена.")
            return
        try:
            os.startfile(self.zapret_root)  # type: ignore[attr-defined]
        except OSError as exc:
            self.write_zapret_log(f"Не смог открыть папку: {exc}")

    def create_vpn_frame(self) -> tk.Frame:
        frame = tk.Frame(
            self.content,
            bg=self.colors["panel_2"],
            highlightbackground=self.colors["line"],
            highlightthickness=1,
        )
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        _canvas, content = self.create_scrollable_area(frame, self.colors["panel_2"])
        content.grid_columnconfigure(0, weight=1)

        header = tk.Frame(content, bg=self.colors["panel_2"])
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 12))
        header.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            header,
            text="VPN",
            fg=self.colors["text"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 20, "bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        subtitle = tk.Label(
            header,
            text="V2rayN: clear system proxy, V3 global и Enable TUN",
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 10),
        )
        subtitle.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.vpn_status_label = tk.Label(
            content,
            text="Статус ещё не загружен.",
            fg=self.colors["muted"],
            bg=self.colors["panel_3"],
            wraplength=760,
            justify=tk.LEFT,
            padx=14,
            pady=12,
            font=("Segoe UI", 10),
        )
        self.vpn_status_label.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 14))

        controls = tk.Frame(content, bg=self.colors["panel_2"])
        controls.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))
        controls.grid_columnconfigure(1, weight=1)

        route_label = tk.Label(
            controls,
            text="Профиль",
            fg=self.colors["muted"],
            bg=self.colors["panel_2"],
            font=("Segoe UI", 10, "bold"),
        )
        route_label.grid(row=0, column=0, sticky="w", padx=(0, 12), pady=(0, 10))

        self.vpn_route_var = tk.StringVar()
        self.vpn_route_combo = ttk.Combobox(
            controls,
            textvariable=self.vpn_route_var,
            values=[],
            state="readonly",
            font=("Segoe UI", 10),
            style="Modern.TCombobox",
        )
        self.vpn_route_combo.grid(row=0, column=1, sticky="ew", pady=(0, 10))

        actions = tk.Frame(content, bg=self.colors["panel_2"])
        actions.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 14))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)

        enable_btn = ttk.Button(actions, text="Включить VPN", style="Accent.TButton", command=self.enable_vpn_profile)
        enable_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 8))

        disable_btn = ttk.Button(actions, text="Отключить VPN", style="Ghost.TButton", command=self.disable_vpn_profile)
        disable_btn.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=(0, 8))

        open_btn = ttk.Button(actions, text="Открыть V2rayN", style="Settings.TButton", command=self.open_v2rayn_app)
        open_btn.grid(row=1, column=0, sticky="ew", padx=(0, 8))

        refresh_btn = ttk.Button(actions, text="Обновить статус", style="Settings.TButton", command=self.refresh_vpn_status)
        refresh_btn.grid(row=1, column=1, sticky="ew", padx=(8, 0))

        utility_actions = tk.Frame(content, bg=self.colors["panel_2"])
        utility_actions.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 14))

        ttk.Button(utility_actions, text="Открыть папку V2rayN", style="Ghost.TButton", command=self.open_vpn_folder).pack(side=tk.LEFT)

        self.vpn_log = tk.Text(
            content,
            height=8,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Consolas", 10),
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["gold_2"],
            relief=tk.FLAT,
            padx=12,
            pady=12,
            bd=0,
        )
        self.vpn_log.grid(row=5, column=0, sticky="ew", padx=18, pady=(0, 18))

        self.load_vpn_routes()
        self.refresh_vpn_status()
        return frame

    def write_vpn_log(self, text: str) -> None:
        self.vpn_log.configure(state=tk.NORMAL)
        self.vpn_log.insert(tk.END, f"{text}\n")
        self.vpn_log.see(tk.END)
        self.vpn_log.configure(state=tk.DISABLED)

    def load_vpn_routes(self) -> None:
        self.vpn_root = find_v2rayn_root()
        self.vpn_routes = list_routes(self.vpn_root)
        self.vpn_route_map = {
            f"{index}. {route.remarks}": route
            for index, route in enumerate(self.vpn_routes, start=1)
        }
        labels = list(self.vpn_route_map.keys())
        self.vpn_route_combo.config(values=labels)
        default_route = get_default_route(self.vpn_routes)
        if default_route:
            for label, route in self.vpn_route_map.items():
                if route.route_id == default_route.route_id:
                    self.vpn_route_var.set(label)
                    break
        elif labels:
            self.vpn_route_var.set(labels[0])
        else:
            self.vpn_route_var.set("")
            self.write_vpn_log("Не нашёл routing-профили V2rayN.")

    def refresh_vpn_status(self) -> None:
        status = get_vpn_status(self.vpn_root)
        self.vpn_root = status.root
        root_text = status.root or "не найдена"
        app_text = "запущен" if status.v2rayn_running else "не запущен"
        cores_text = ", ".join(status.core_processes) if status.core_processes else "нет"
        tun_text = "включен в конфиге" if status.tun_enabled else "выключен в конфиге"
        self.vpn_status_label.config(
            text=(
                f"Папка: {root_text}\n"
                f"V2rayN: {app_text}\n"
                f"Ядра: {cores_text}\n"
                f"TUN: {tun_text}, адаптер: {status.tun_adapter_status}\n"
                f"Системный proxy: {status.system_proxy}\n"
                f"Routing: {status.active_route}"
            )
        )

    def enable_vpn_profile(self) -> None:
        selected = self.vpn_route_var.get()
        route = self.vpn_route_map.get(selected)
        message = enable_vpn(route, self.vpn_root)
        self.write_vpn_log(message)
        self.write_log("Система", message)
        self.root.after(4500, self.refresh_vpn_status)

    def disable_vpn_profile(self) -> None:
        message = disable_vpn(self.vpn_root)
        self.write_vpn_log(message)
        self.write_log("Система", message)
        self.root.after(4500, self.refresh_vpn_status)

    def open_v2rayn_app(self) -> None:
        message = start_v2rayn(self.vpn_root)
        self.write_vpn_log(message)
        self.write_log("Система", message)
        self.root.after(2500, self.refresh_vpn_status)

    def open_vpn_folder(self) -> None:
        if not self.vpn_root:
            self.write_vpn_log("Папка V2rayN не найдена.")
            return
        try:
            os.startfile(self.vpn_root)  # type: ignore[attr-defined]
        except OSError as exc:
            self.write_vpn_log(f"Не смог открыть папку: {exc}")

    def show_app(self, app_id: str) -> None:
        if app_id not in self.app_frames:
            app = self.registry.get(app_id)
            if not app:
                app_id = "hub"
            else:
                self.app_frames[app_id] = self.create_placeholder_frame(app)

        for frame in self.app_frames.values():
            frame.grid_remove()

        frame = self.app_frames[app_id]
        frame.grid()
        frame.tkraise()
        self.active_app_id = app_id
        self.update_header_for_app(app_id)
        self.refresh_nav_buttons()

    def update_header_for_app(self, app_id: str) -> None:
        if app_id == "hub":
            self.header_kicker.config(text="Локальный рабочий центр")
            self.header_title.config(text="Главная")
            self.header_hint.config(text="Выберите приложение или добавьте новое через реестр хаба")
            self.header_badge.config(text="CREATOR: HOLY MOLY")
            if not self.running:
                self.status_chip.config(text="ХАБ", bg=self.colors["chip"])
                self.set_status("Выберите приложение")
            return

        if app_id == "profiles":
            self.header_kicker.config(text="Профили ПК")
            self.header_title.config(text="Игры и работа")
            self.header_hint.config(text="Игры слева, работа справа, быстрые режимы в левом верхнем углу")
            self.header_badge.config(text="MODES")
            if not self.running:
                self.status_chip.config(text="ГОТОВО", bg=self.colors["chip"])
                self.set_status("Профили ПК")
            return

        if app_id == "music":
            self.header_kicker.config(text="Медиа")
            self.header_title.config(text="Плеер")
            self.header_hint.config(text="Локальная библиотека, поиск и визуализатор")
            self.header_badge.config(text="PLAYER")
            if not self.running:
                self.status_chip.config(text="ГОТОВО", bg=self.colors["chip"])
                self.set_status("Локальный проигрыватель")
            return

        if app_id == "zapret":
            self.header_kicker.config(text="Сетевой инструмент")
            self.header_title.config(text="Zapret")
            self.header_hint.config(text="Установка и удаление стратегий Flowseal zapret")
            self.header_badge.config(text="TRAFFIC")
            if not self.running:
                self.status_chip.config(text="ГОТОВО", bg=self.colors["chip"])
                self.set_status("Стратегии трафика")
            return

        if app_id == "vpn":
            self.header_kicker.config(text="Сетевой инструмент")
            self.header_title.config(text="VPN")
            self.header_hint.config(text="Включение V2rayN с clear system proxy, V3 global и TUN")
            self.header_badge.config(text="V2RAYN И TUN")
            if not self.running:
                self.status_chip.config(text="ГОТОВО", bg=self.colors["chip"])
                self.set_status("V2rayN и TUN")
            return

        app = self.registry.get(app_id)
        if not app:
            return

        self.header_kicker.config(text="Приложение хаба")
        self.header_title.config(text=app.title)
        if app.app_id == "assistant":
            self.header_hint.config(text="Скажи «пятница» или введи команду вручную")
        elif app.app_id == "profiles":
            self.header_hint.config(text="Игровой и рабочий режимы с быстрым запуском приложений")
        elif app.app_id == "vpn":
            self.header_hint.config(text="Включение V2rayN с clear system proxy, V3 global и TUN")
        else:
            self.header_hint.config(text="Заготовка готова к развитию")
        self.header_badge.config(text=app.subtitle.upper())
        if not self.running:
            self.status_chip.config(text="ГОТОВО" if app.status == "ready" else "СКОРО", bg=self.colors["chip"])
            self.set_status(app.subtitle)

    def refresh_nav_buttons(self) -> None:
        for app_id, button in self.nav_buttons.items():
            active = app_id == self.active_app_id
            button.config(
                bg=self.colors["crimson"] if active else self.colors["soft"],
                fg=self.colors["text"] if active else self.colors["muted"],
            )
        if hasattr(self, "profile_open_button"):
            profile_active = self.active_app_id == "profiles"
            self.profile_open_button.config(
                bg=self.colors["crimson"] if profile_active else self.colors["soft"],
                fg=self.colors["text"] if profile_active else self.colors["muted"],
            )
        if hasattr(self, "zapret_open_button"):
            zapret_active = self.active_app_id == "zapret"
            self.zapret_open_button.config(
                bg=self.colors["crimson"] if zapret_active else self.colors["soft"],
                fg=self.colors["text"] if zapret_active else self.colors["muted"],
            )
        if hasattr(self, "vpn_open_button"):
            vpn_active = self.active_app_id == "vpn"
            self.vpn_open_button.config(
                bg=self.colors["crimson"] if vpn_active else self.colors["soft"],
                fg=self.colors["text"] if vpn_active else self.colors["muted"],
            )

    def begin_background_work(self, message: str = "Думаю") -> None:
        self.active_command_count += 1
        self.thinking_message = message
        if self.active_command_count == 1:
            self.thinking_after_id = self.root.after(250, self.show_thinking_banner)

    def finish_background_work(self) -> None:
        self.active_command_count = max(0, self.active_command_count - 1)
        if self.active_command_count:
            return

        if self.thinking_after_id:
            self.root.after_cancel(self.thinking_after_id)
            self.thinking_after_id = None
        if self.thinking_animation_id:
            self.root.after_cancel(self.thinking_animation_id)
            self.thinking_animation_id = None
        self.thinking_banner.place_forget()

    def show_thinking_banner(self) -> None:
        self.thinking_after_id = None
        if not self.active_command_count:
            return
        self.thinking_step = 0
        self.thinking_banner.place(relx=0.5, y=12, anchor="n")
        self.thinking_banner.lift()
        self.animate_thinking_banner()

    def animate_thinking_banner(self) -> None:
        if not self.active_command_count:
            return
        dots = "." * (self.thinking_step % 4)
        self.thinking_banner.config(text=f"{self.thinking_message}{dots}")
        self.thinking_step += 1
        self.thinking_animation_id = self.root.after(420, self.animate_thinking_banner)

    def on_window_resize(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.widget is not self.root:
            return
        if self.resize_after_id:
            self.root.after_cancel(self.resize_after_id)
        self.resize_after_id = self.root.after(90, self.apply_window_resize)

    def apply_window_resize(self) -> None:
        self.resize_after_id = None
        self.layout_dashboard_cards()
        compact = self.root.winfo_height() < 720 or self.root.winfo_width() < 1120
        if compact == self.compact_mode:
            return
        self.compact_mode = compact
        if compact:
            self.sidebar.config(width=228)
            self.brand_mark.grid_remove()
            self.brand_title.grid_remove()
            self.subtitle.grid_remove()
            self.ornament.grid_remove()
            self.footer.grid_remove()
            self.nav_label.grid_remove()
            self.quick_label.grid_remove()
            self.status_label.config(font=("Segoe UI", 9))
        else:
            self.sidebar.config(width=268)
            self.brand_mark.grid()
            self.brand_title.grid()
            self.subtitle.grid()
            self.ornament.grid()
            self.footer.grid()
            self.nav_label.grid()
            self.quick_label.grid()
            self.status_label.config(font=("Segoe UI", 10))

    def configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        colors = self.colors
        style.configure(".", borderwidth=0, focusthickness=0)
        style.configure(
            "Accent.TButton",
            font=("Segoe UI", 10, "bold"),
            foreground=colors["text"],
            background=colors["crimson"],
            borderwidth=0,
            padding=(18, 11),
        )
        style.map(
            "Accent.TButton",
            background=[
                ("active", colors["crimson_hot"]),
                ("pressed", colors["line_hot"]),
                ("disabled", colors["panel_3"]),
            ],
            foreground=[("disabled", colors["dim"])],
        )

        style.configure(
            "Ghost.TButton",
            font=("Segoe UI", 10, "bold"),
            foreground=colors["text"],
            background=colors["soft"],
            borderwidth=0,
            padding=(18, 11),
        )
        style.map(
            "Ghost.TButton",
            background=[
                ("active", colors["panel_3"]),
                ("pressed", colors["panel"]),
                ("disabled", colors["panel_2"]),
            ],
            foreground=[("disabled", colors["dim"])],
        )

        style.configure(
            "Settings.TButton",
            font=("Segoe UI", 10, "bold"),
            foreground=colors["gold_2"],
            background=colors["chip"],
            borderwidth=0,
            padding=(18, 11),
        )
        style.map(
            "Settings.TButton",
            background=[
                ("active", colors["panel_3"]),
                ("pressed", colors["panel"]),
                ("disabled", colors["panel_2"]),
            ],
            foreground=[("disabled", colors["dim"])],
        )

        style.configure(
            "Modern.TCombobox",
            fieldbackground=colors["input"],
            background=colors["panel_3"],
            foreground=colors["text"],
            arrowcolor=colors["gold"],
            bordercolor=colors["line"],
            lightcolor=colors["line"],
            darkcolor=colors["line"],
            insertcolor=colors["gold_2"],
            borderwidth=0,
            padding=(8, 8),
        )
        style.map(
            "Modern.TCombobox",
            fieldbackground=[
                ("readonly", colors["input"]),
                ("disabled", colors["panel"]),
                ("focus", colors["input"]),
            ],
            foreground=[
                ("readonly", colors["text"]),
                ("disabled", colors["muted"]),
                ("focus", colors["text"]),
            ],
            selectbackground=[("readonly", colors["crimson"])],
            selectforeground=[("readonly", colors["text"])],
            background=[("active", colors["panel_3"]), ("disabled", colors["panel"])],
            bordercolor=[("focus", colors["crimson"]), ("active", colors["gold"])],
            arrowcolor=[("active", colors["gold_2"]), ("disabled", colors["muted"])],
        )

        style.configure(
            "Modern.TNotebook",
            background=colors["panel"],
            borderwidth=0,
            tabmargins=(0, 0, 0, 10),
        )
        style.configure(
            "Modern.TNotebook.Tab",
            font=("Segoe UI", 10, "bold"),
            foreground=colors["muted"],
            background=colors["soft"],
            padding=(16, 10),
        )
        style.map(
            "Modern.TNotebook.Tab",
            background=[("selected", colors["crimson"]), ("active", colors["panel_3"])],
            foreground=[("selected", colors["text"]), ("active", colors["text"])],
        )

        self.root.option_add("*TCombobox*Listbox.background", colors["input"])
        self.root.option_add("*TCombobox*Listbox.foreground", colors["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", colors["crimson"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", colors["text"])
        self.root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))
        self.root.option_add("*TCombobox*Listbox.borderWidth", 0)
        self.root.option_add("*TCombobox*Listbox.highlightThickness", 1)
        self.root.option_add("*TCombobox*Listbox.highlightColor", colors["line"])
        self.root.option_add("*TCombobox*Listbox.highlightBackground", colors["line"])

    def write_log(self, who: str, text: str) -> None:
        self.log.configure(state=tk.NORMAL)
        prefix = f"[{who}] "
        tag = "system"
        if who == "Вы":
            tag = "user"
        elif who == "Ассистент":
            tag = "assistant"
        elif who == "Ошибка":
            tag = "error"
        elif who == "Audio":
            tag = "audio"

        self.log.insert(tk.END, prefix, tag)
        self.log.insert(tk.END, f"{text}\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def set_status(self, text: str) -> None:
        self.status_label.config(text=text)

    def on_assistant_say(self, text: str) -> None:
        self.root.after(0, lambda: self.write_log("Ассистент", text))

    def ensure_model(self) -> bool:
        if self.model and self.recognizer:
            return True

        model_path = find_model_path()
        if not model_path:
            messagebox.showerror(
                "Модель не найдена",
                "Не найдена Vosk-модель. Скачайте модель RU и положите в папку models."
            )
            self.write_log("Система", "Не найдена модель Vosk. См. README.md")
            self.set_status("Ошибка: модель не найдена")
            self.status_chip.config(text="ОШИБКА", bg=self.colors["danger"])
            return False

        self.write_log("Система", f"Загрузка модели: {model_path}")
        self.model = Model(model_path)
        self.recognizer = KaldiRecognizer(self.model, SAMPLE_RATE)
        return True

    def start_listening(self) -> None:
        if self.running:
            return

        self.show_app("assistant")

        if not self.ensure_model():
            return

        if self.recognizer and hasattr(self.recognizer, "Reset"):
            self.recognizer.Reset()

        self.running = True
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.awaiting_command = False
        self.set_status("Ожидаю слово 'пятница'")
        self.status_chip.config(text="СЛУШАЮ", bg=self.colors["green"])
        self.write_log("Система", f"Микрофон: {self.get_microphone_label(self.microphone_device_id)}")

        self.worker_thread = threading.Thread(target=self.listen_loop, daemon=True)
        self.worker_thread.start()
        self.assistant.say("Голосовой режим включен. Жду кодовое слово для активации.")

    def stop_listening(self) -> None:
        if not self.running:
            return

        self.running = False
        self.awaiting_command = False
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.set_status("Прослушивание остановлено")
        self.status_chip.config(text="ПАУЗА", bg=self.colors["chip"])
        self.write_log("Система", "Прослушивание остановлено.")

    def on_manual_command(self, event=None) -> None:  # type: ignore[no-untyped-def]
        command = self.command_entry.get().strip()
        if not command:
            return

        self.command_entry.delete(0, tk.END)
        self.process_command(command)

    def process_command(self, command: str, log_user: bool = True) -> None:
        if log_user:
            self.write_log("Вы", command)

        self.begin_background_work("Думаю")

        def worker() -> None:
            try:
                keep_running = handle_command(command, self.assistant)
            except Exception as exc:  # pylint: disable=broad-except
                keep_running = True
                message = f"Команда не выполнена: {exc}"
                self.root.after(0, lambda msg=message: self.write_log("Ошибка", msg))

            def finish() -> None:
                self.finish_background_work()
                if not keep_running:
                    self.stop_listening()

            self.root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def listen_loop(self) -> None:
        if not self.recognizer:
            return

        audio_queue: queue.Queue[bytes] = queue.Queue()
        device_id = self.microphone_device_id

        def callback(indata, frames, time, status):  # type: ignore[no-untyped-def]
            if status:
                self.root.after(0, lambda: self.write_log("Audio", str(status)))
            audio_queue.put(bytes(indata))

        try:
            with sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                blocksize=BLOCK_SIZE,
                dtype="int16",
                channels=1,
                device=device_id,
                callback=callback,
            ):
                while self.running:
                    try:
                        data = audio_queue.get(timeout=0.2)
                    except queue.Empty:
                        continue

                    now = time.monotonic()
                    if now - self.last_audio_level_at > 0.6:
                        self.last_audio_level_at = now
                        level = self.audio_level_percent(data)
                        if level > 1:
                            self.root.after(0, lambda lvl=level: self.set_status(f"Слышу микрофон: {lvl}%"))

                    if self.recognizer.AcceptWaveform(data):
                        result = json.loads(self.recognizer.Result())
                        phrase = result.get("text", "").strip()
                        if phrase:
                            self.root.after(0, lambda p=phrase: self.process_voice_phrase(p))
                    else:
                        result = json.loads(self.recognizer.PartialResult())
                        partial = result.get("partial", "").strip()
                        if partial and partial != self.last_partial_phrase and now - self.last_partial_at > 0.8:
                            self.last_partial_phrase = partial
                            self.last_partial_at = now
                            self.root.after(0, lambda p=partial: self.set_status(f"Распознаю: {p}"))
        except Exception as exc:  # pylint: disable=broad-except
            self.root.after(0, lambda: self.write_log("Ошибка", f"Проблема с микрофоном: {exc}"))
            self.root.after(0, lambda: self.set_status("Ошибка доступа к микрофону"))
            self.root.after(0, lambda: self.status_chip.config(text="ОШИБКА", bg=self.colors["danger"]))
            self.root.after(0, self.stop_listening)

    def process_voice_phrase(self, phrase: str) -> None:
        self.write_log("Вы", phrase)

        if self.awaiting_command:
            self.awaiting_command = False
            self.set_status(f"Ожидаю слово '{WAKE_WORD}'")
            self.process_command(phrase, log_user=False)
            return

        inline_command = extract_command_from_wake_phrase(phrase)
        if inline_command:
            self.set_status(f"Ожидаю слово '{WAKE_WORD}'")
            self.process_command(inline_command, log_user=False)
            return

        if contains_wake_word(phrase):
            self.awaiting_command = True
            self.set_status("Слушаю команду после активации")
            self.write_log("Система", "Активация по слову 'пятница'. Говорите команду.")

    def on_close(self) -> None:
        self.app_closing = True
        self.running = False
        if self.profiles_load_after_id:
            self.root.after_cancel(self.profiles_load_after_id)
            self.profiles_load_after_id = None
        if self.music_update_after_id:
            self.root.after_cancel(self.music_update_after_id)
            self.music_update_after_id = None
        if self.music_visualizer_after_id:
            self.root.after_cancel(self.music_visualizer_after_id)
            self.music_visualizer_after_id = None
        if self.resize_after_id:
            self.root.after_cancel(self.resize_after_id)
            self.resize_after_id = None
        if self.mobile_music_server:
            self.mobile_music_server.stop()
            self.mobile_music_server = None
        if self.vps_music_relay:
            self.vps_music_relay.stop()
            self.vps_music_relay = None
        self.cloudflare_tunnel.stop()
        self.music_player.close()
        self.root.destroy()

    def open_settings_window(self) -> None:
        settings = AI_AGENT.get_settings()
        tts_settings = self.assistant.get_tts_settings()
        colors = self.colors

        window = tk.Toplevel(self.root)
        window.title("Настройки")
        window.geometry("940x760")
        window.minsize(760, 560)
        window.configure(bg=colors["bg"])
        window.transient(self.root)
        window.grab_set()

        outer = tk.Frame(window, bg=colors["bg"])
        outer.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        scroll_shell = tk.Frame(
            outer,
            bg=colors["panel"],
            highlightbackground=colors["line"],
            highlightthickness=1,
        )
        scroll_shell.grid(row=0, column=0, sticky="nsew")
        scroll_shell.grid_rowconfigure(0, weight=1)
        scroll_shell.grid_columnconfigure(0, weight=1)

        action_bar = tk.Frame(
            outer,
            bg=colors["panel"],
            highlightbackground=colors["line"],
            highlightthickness=1,
        )
        action_bar.grid(row=1, column=0, sticky="ew", pady=(10, 0))

        notebook = ttk.Notebook(scroll_shell, style="Modern.TNotebook")
        notebook.grid(row=0, column=0, sticky="nsew", padx=14, pady=14)

        def make_tab() -> tk.Frame:
            tab = tk.Frame(notebook, bg=colors["panel"])
            tab.grid_rowconfigure(0, weight=1)
            tab.grid_columnconfigure(0, weight=1)
            return tab

        def make_tab_content(tab: tk.Frame) -> tk.Frame:
            _canvas, content = self.create_scrollable_area(tab, colors["panel"])
            content.grid_columnconfigure(0, weight=1)
            frame = tk.Frame(content, bg=colors["panel"])
            frame.grid(row=0, column=0, sticky="ew", padx=18, pady=18)
            frame.grid_columnconfigure(1, weight=1)
            return frame

        def add_header(parent: tk.Frame, text: str, subtitle: str) -> int:
            header = tk.Label(
                parent,
                text=text,
                fg=colors["text"],
                bg=colors["panel"],
                font=("Segoe UI", 16, "bold"),
            )
            header.grid(row=0, column=0, columnspan=2, sticky="w")
            sub = tk.Label(
                parent,
                text=subtitle,
                fg=colors["muted"],
                bg=colors["panel"],
                wraplength=650,
                justify=tk.LEFT,
                font=("Segoe UI", 10),
            )
            sub.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 18))
            return 2

        def add_label(parent: tk.Frame, row: int, text: str) -> tk.Label:
            label = tk.Label(
                parent,
                text=text,
                fg=colors["muted"],
                bg=colors["panel"],
                font=("Segoe UI", 10, "bold"),
            )
            label.grid(row=row, column=0, sticky="w", pady=(0, 10), padx=(0, 14))
            return label

        def make_entry(parent: tk.Frame, row: int, text: str, value: str, show: str | None = None) -> tk.Entry:
            add_label(parent, row, text)
            entry = tk.Entry(
                parent,
                show=show,
                bg=colors["input"],
                fg=colors["text"],
                disabledbackground=colors["panel_2"],
                disabledforeground=colors["muted"],
                insertbackground=colors["gold_2"],
                relief=tk.FLAT,
                font=("Segoe UI", 10),
            )
            entry.grid(row=row, column=1, sticky="ew", pady=(0, 10))
            entry.insert(0, value)
            return entry

        ai_tab = make_tab()
        mic_tab = make_tab()
        friday_tab = make_tab()
        voice_tab = make_tab()
        appearance_tab = make_tab()
        notebook.add(ai_tab, text="ИИ")
        notebook.add(mic_tab, text="Микрофон")
        notebook.add(friday_tab, text="Пятница")
        notebook.add(voice_tab, text="Голос")
        notebook.add(appearance_tab, text="Внешний вид")

        ai_frame = make_tab_content(ai_tab)
        mic_frame = make_tab_content(mic_tab)
        friday_frame = make_tab_content(friday_tab)
        voice_frame = make_tab_content(voice_tab)
        appearance_frame = make_tab_content(appearance_tab)

        row = add_header(
            ai_frame,
            "ИИ",
            "Выберите платный OpenAI API или локальную Ollama. Остальные приложения хаба продолжат работать без ключа.",
        )

        provider_map = {
            "OpenAI API (платно)": "openai",
            "Ollama локально (бесплатно)": "ollama",
        }
        provider_reverse = {v: k for k, v in provider_map.items()}
        provider_var = tk.StringVar(
            value=provider_reverse.get(settings.get("ai_provider", DEFAULT_AI_PROVIDER), "OpenAI API (платно)")
        )
        add_label(ai_frame, row, "Провайдер")
        provider_combo = ttk.Combobox(
            ai_frame,
            textvariable=provider_var,
            values=list(provider_map.keys()),
            state="readonly",
            font=("Segoe UI", 10),
            style="Modern.TCombobox",
        )
        provider_combo.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        row += 1

        add_label(ai_frame, row, "OpenAI API Key")
        api_row = tk.Frame(ai_frame, bg=colors["panel"])
        api_row.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        api_row.grid_columnconfigure(0, weight=1)
        api_entry = tk.Entry(
            api_row,
            show="*",
            bg=colors["input"],
            fg=colors["text"],
            disabledbackground=colors["panel_2"],
            disabledforeground=colors["muted"],
            insertbackground=colors["gold_2"],
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        api_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        api_entry.insert(0, settings.get("openai_api_key", ""))
        open_key_page_btn = ttk.Button(
            api_row,
            text="Где взять ключ",
            style="Settings.TButton",
            command=lambda: webbrowser.open("https://platform.openai.com/api-keys"),
        )
        open_key_page_btn.grid(row=0, column=1, sticky="e")
        row += 1

        model_entry = make_entry(ai_frame, row, "Модель", settings.get("openai_model", DEFAULT_OPENAI_MODEL))
        row += 1
        base_url_entry = make_entry(ai_frame, row, "Base URL", settings.get("openai_base_url", DEFAULT_OPENAI_BASE_URL))
        row += 1
        ollama_model_entry = make_entry(ai_frame, row, "Ollama модель", settings.get("ollama_model", DEFAULT_OLLAMA_MODEL))
        row += 1

        add_label(ai_frame, row, "Ollama URL")
        ollama_url_row = tk.Frame(ai_frame, bg=colors["panel"])
        ollama_url_row.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        ollama_url_row.grid_columnconfigure(0, weight=1)
        ollama_url_entry = tk.Entry(
            ollama_url_row,
            bg=colors["input"],
            fg=colors["text"],
            disabledbackground=colors["panel_2"],
            disabledforeground=colors["muted"],
            insertbackground=colors["gold_2"],
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        )
        ollama_url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ollama_url_entry.insert(0, settings.get("ollama_base_url", DEFAULT_OLLAMA_BASE_URL))
        ollama_page_btn = ttk.Button(
            ollama_url_row,
            text="Сайт Ollama",
            style="Settings.TButton",
            command=lambda: webbrowser.open("https://ollama.com"),
        )
        ollama_page_btn.grid(row=0, column=1, sticky="e")
        row += 1

        hint = tk.Label(
            ai_frame,
            text="Для бесплатного режима выберите 'Ollama локально (бесплатно)'.",
            fg=colors["dim"],
            bg=colors["panel"],
            wraplength=650,
            justify=tk.LEFT,
            font=("Segoe UI", 9),
        )
        hint.grid(row=row, column=0, columnspan=2, sticky="w", pady=(2, 18))

        row = add_header(
            mic_frame,
            "Микрофон",
            "Выберите устройство ввода для Пятницы. Проверка покажет, видит ли приложение звук с выбранного микрофона.",
        )

        microphone_options = self.get_microphone_options()
        microphone_map = {label: device_id for label, device_id in microphone_options}
        current_device_id = self.microphone_device_id
        current_microphone_label = microphone_options[0][0]
        for label, device_id in microphone_options:
            if device_id == current_device_id:
                current_microphone_label = label
                break

        microphone_var = tk.StringVar(value=current_microphone_label)
        add_label(mic_frame, row, "Устройство ввода")
        microphone_combo = ttk.Combobox(
            mic_frame,
            textvariable=microphone_var,
            values=[label for label, _device_id in microphone_options],
            state="readonly",
            font=("Segoe UI", 10),
            style="Modern.TCombobox",
        )
        microphone_combo.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        row += 1

        mic_actions = tk.Frame(mic_frame, bg=colors["panel"])
        mic_actions.grid(row=row, column=1, sticky="w", pady=(0, 10))
        row += 1

        mic_status = tk.Label(
            mic_frame,
            text="Выберите физический микрофон и нажмите проверку.",
            fg=colors["dim"],
            bg=colors["panel"],
            wraplength=620,
            justify=tk.LEFT,
            font=("Segoe UI", 9),
        )
        mic_status.grid(row=row, column=1, sticky="w", pady=(0, 8))

        def show_mic_test_result(message: str, ok: bool) -> None:
            mic_status.config(text=message, fg=colors["green"] if ok else colors["danger"])

        test_mic_btn = ttk.Button(
            mic_actions,
            text="Проверить микрофон",
            style="Ghost.TButton",
            command=lambda: self.test_microphone_device(
                microphone_map.get(microphone_var.get()),
                show_mic_test_result,
            ),
        )
        test_mic_btn.pack(side=tk.LEFT)

        row = add_header(
            friday_frame,
            "Пятница",
            "Здесь собраны настройки поведения голосового ассистента и все команды, которые сейчас понимает маршрутизатор.",
        )

        friday_items = [
            ("Кодовое слово", f"Сейчас ассистент ждёт слово «{WAKE_WORD}»."),
            ("Команда после активации", "После кодового слова можно сказать команду отдельной фразой или сразу в одной фразе."),
            ("Защита от самореакции", "При запуске голосового режима Пятница больше не произносит своё кодовое слово."),
            ("Telegram", "Команды Telegram открывают TgWsProxy_windows, затем Telegram Desktop."),
        ]
        for title, value in friday_items:
            add_label(friday_frame, row, title)
            value_label = tk.Label(
                friday_frame,
                text=value,
                fg=colors["text"],
                bg=colors["panel"],
                wraplength=620,
                justify=tk.LEFT,
                font=("Segoe UI", 10),
            )
            value_label.grid(row=row, column=1, sticky="w", pady=(0, 12))
            row += 1

        commands_title = tk.Label(
            friday_frame,
            text="Команды",
            fg=colors["text"],
            bg=colors["panel"],
            font=("Segoe UI", 13, "bold"),
        )
        commands_title.grid(row=row, column=0, columnspan=2, sticky="w", pady=(12, 10))
        row += 1

        for group_title, commands in FRIDAY_COMMAND_GROUPS:
            group = tk.Frame(
                friday_frame,
                bg=colors["soft"],
                highlightbackground=colors["line"],
                highlightthickness=1,
            )
            group.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 10))
            group.grid_columnconfigure(0, weight=1)
            group_header = tk.Label(
                group,
                text=group_title,
                fg=colors["gold"],
                bg=colors["soft"],
                font=("Segoe UI", 10, "bold"),
            )
            group_header.grid(row=0, column=0, sticky="w", padx=14, pady=(12, 4))
            command_text = "\n".join(f"• {command}" for command in commands)
            command_label = tk.Label(
                group,
                text=command_text,
                fg=colors["text"],
                bg=colors["soft"],
                wraplength=680,
                justify=tk.LEFT,
                font=("Segoe UI", 10),
            )
            command_label.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 12))
            row += 1

        friday_tip = tk.Label(
            friday_frame,
            text="Если ассистент не слышит команду, сначала проверьте вкладку «Микрофон», затем перезапустите голосовой режим.",
            fg=colors["dim"],
            bg=colors["panel"],
            wraplength=650,
            justify=tk.LEFT,
            font=("Segoe UI", 9),
        )
        friday_tip.grid(row=row, column=0, columnspan=2, sticky="w", pady=(8, 0))

        row = add_header(
            voice_frame,
            "Голос",
            "Настройте системный голос, темп и громкость ответов ассистента.",
        )

        voice_options = self.assistant.get_voice_options()
        voice_labels: list[str] = []
        voice_map: dict[str, str] = {}
        for index, (name, voice_id) in enumerate(voice_options, start=1):
            label = f"{index}: {name}"
            voice_labels.append(label)
            voice_map[label] = voice_id
        if not voice_labels:
            voice_labels = ["Системный голос"]
            voice_map[voice_labels[0]] = ""

        current_voice_label = voice_labels[0]
        for label, voice_id in voice_map.items():
            if voice_id == tts_settings["tts_voice_id"]:
                current_voice_label = label
                break

        voice_var = tk.StringVar(value=current_voice_label)
        add_label(voice_frame, row, "Голос ассистента")
        voice_combo = ttk.Combobox(
            voice_frame,
            textvariable=voice_var,
            values=voice_labels,
            state="readonly",
            font=("Segoe UI", 10),
            style="Modern.TCombobox",
        )
        voice_combo.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        row += 1

        add_label(voice_frame, row, "Темп")
        rate_var = tk.IntVar(value=int(tts_settings["tts_rate"]))
        rate_scale = tk.Scale(
            voice_frame,
            from_=120,
            to=190,
            orient=tk.HORIZONTAL,
            variable=rate_var,
            bg=colors["panel"],
            fg=colors["text"],
            troughcolor=colors["input"],
            activebackground=colors["crimson"],
            highlightthickness=0,
            length=320,
        )
        rate_scale.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        row += 1

        add_label(voice_frame, row, "Громкость")
        volume_var = tk.IntVar(value=int(float(tts_settings["tts_volume"]) * 100))
        volume_scale = tk.Scale(
            voice_frame,
            from_=20,
            to=100,
            orient=tk.HORIZONTAL,
            variable=volume_var,
            bg=colors["panel"],
            fg=colors["text"],
            troughcolor=colors["input"],
            activebackground=colors["crimson"],
            highlightthickness=0,
            length=320,
        )
        volume_scale.grid(row=row, column=1, sticky="ew", pady=(0, 10))
        row += 1

        voice_actions = tk.Frame(voice_frame, bg=colors["panel"])
        voice_actions.grid(row=row, column=1, sticky="w", pady=(0, 10))

        def test_voice() -> None:
            self.assistant.update_tts_settings(
                voice_id=voice_map.get(voice_var.get(), ""),
                rate=rate_var.get(),
                volume=volume_var.get() / 100,
                persist=False,
            )
            self.assistant.say("Так звучит мой новый голос. Мягче, спокойнее и чуть живее.")

        test_voice_btn = ttk.Button(voice_actions, text="Послушать", style="Ghost.TButton", command=test_voice)
        test_voice_btn.pack(side=tk.LEFT)

        row = add_header(
            appearance_frame,
            "Внешний вид",
            "Выберите палитру плиткой. Хаб перекрасится сразу, без перезапуска.",
        )

        selected_theme_var = tk.StringVar(value=self.theme_id)
        theme_tiles: dict[str, tk.Frame] = {}
        theme_tile_labels: dict[str, tuple[tk.Label, tk.Label]] = {}
        theme_tile_swatches: dict[str, list[tk.Frame]] = {}
        theme_tile_swatch_rows: dict[str, tk.Frame] = {}

        theme_grid = tk.Frame(appearance_frame, bg=colors["panel"])
        theme_grid.grid(row=row, column=0, columnspan=2, sticky="ew")
        theme_grid.grid_columnconfigure(0, weight=1)
        theme_grid.grid_columnconfigure(1, weight=1)
        row += 1

        def paint_theme_tiles() -> None:
            current_colors = self.colors
            for theme_id, tile in theme_tiles.items():
                selected = selected_theme_var.get() == theme_id
                tile.config(
                    bg=current_colors["panel_3"] if selected else current_colors["soft"],
                    highlightbackground=current_colors["crimson"] if selected else current_colors["line"],
                    highlightthickness=2 if selected else 1,
                )
                title_label, description_label = theme_tile_labels[theme_id]
                title_label.config(
                    bg=current_colors["panel_3"] if selected else current_colors["soft"],
                    fg=current_colors["text"] if selected else current_colors["muted"],
                )
                description_label.config(
                    bg=current_colors["panel_3"] if selected else current_colors["soft"],
                    fg=current_colors["muted"],
                )
                swatch_row = theme_tile_swatch_rows.get(theme_id)
                if swatch_row:
                    swatch_row.config(bg=current_colors["panel_3"] if selected else current_colors["soft"])
                palette = THEMES[theme_id]["colors"]
                for swatch, key in zip(theme_tile_swatches.get(theme_id, []), ("bg", "panel", "panel_3", "text", "gold", "crimson")):
                    swatch.config(bg=palette[key], highlightbackground=palette["line"])

        def select_theme_tile(theme_id: str) -> None:
            selected_theme_var.set(theme_id)
            self.apply_theme(theme_id, persist=True)
            paint_theme_tiles()
            self.write_log("Система", f"Тема применена: {THEMES[theme_id]['label']}.")

        for index, (theme_id, theme) in enumerate(THEMES.items()):
            palette = theme["colors"]
            tile = tk.Frame(
                theme_grid,
                bg=colors["soft"],
                highlightbackground=colors["line"],
                highlightthickness=1,
                cursor="hand2",
            )
            tile.grid(row=index // 2, column=index % 2, sticky="ew", padx=(0, 10) if index % 2 == 0 else (10, 0), pady=(0, 14))
            tile.grid_columnconfigure(0, weight=1)

            title = tk.Label(
                tile,
                text=str(theme["label"]),
                fg=colors["text"],
                bg=colors["soft"],
                anchor="w",
                font=("Segoe UI", 11, "bold"),
                cursor="hand2",
            )
            title.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))

            description = tk.Label(
                tile,
                text=str(theme["description"]),
                fg=colors["muted"],
                bg=colors["soft"],
                wraplength=330,
                justify=tk.LEFT,
                anchor="w",
                font=("Segoe UI", 9),
                cursor="hand2",
            )
            description.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 10))

            swatch_row = tk.Frame(tile, bg=colors["soft"], cursor="hand2")
            swatch_row.grid(row=2, column=0, sticky="w", padx=14, pady=(0, 14))
            swatches: list[tk.Frame] = []
            for column, key in enumerate(("bg", "panel", "panel_3", "text", "gold", "crimson")):
                swatch = tk.Frame(
                    swatch_row,
                    width=34,
                    height=22,
                    bg=palette[key],
                    highlightbackground=palette["line"],
                    highlightthickness=1,
                    cursor="hand2",
                )
                swatch.grid(row=0, column=column, padx=(0, 6))
                swatch.grid_propagate(False)
                swatch.bind("<Button-1>", lambda _event, theme_id=theme_id: select_theme_tile(theme_id))
                swatches.append(swatch)

            for widget in (tile, title, description, swatch_row):
                widget.bind("<Button-1>", lambda _event, theme_id=theme_id: select_theme_tile(theme_id))

            theme_tiles[theme_id] = tile
            theme_tile_labels[theme_id] = (title, description)
            theme_tile_swatches[theme_id] = swatches
            theme_tile_swatch_rows[theme_id] = swatch_row

        paint_theme_tiles()

        instant_note = tk.Label(
            appearance_frame,
            text="Тема применяется сразу и сохраняется автоматически. Кнопка «Сохранить» ниже нужна для ИИ, микрофона и голоса.",
            fg=colors["muted"],
            bg=colors["panel"],
            wraplength=700,
            justify=tk.LEFT,
            font=("Segoe UI", 10),
        )
        instant_note.grid(row=row, column=0, columnspan=2, sticky="w", pady=(2, 0))

        btns = tk.Frame(action_bar, bg=colors["panel"])
        btns.pack(fill=tk.X, padx=14, pady=12)

        def update_provider_view() -> None:
            selected = provider_map.get(provider_var.get(), DEFAULT_AI_PROVIDER)
            openai_state = tk.NORMAL if selected == "openai" else tk.DISABLED
            ollama_state = tk.NORMAL if selected == "ollama" else tk.DISABLED
            api_entry.config(state=openai_state)
            open_key_page_btn.config(state=openai_state)
            model_entry.config(state=openai_state)
            base_url_entry.config(state=openai_state)
            ollama_model_entry.config(state=ollama_state)
            ollama_url_entry.config(state=ollama_state)
            ollama_page_btn.config(state=ollama_state)
            if selected == "openai":
                hint.config(text="OpenAI требует API-ключ.")
            else:
                hint.config(text="Бесплатный режим: локальная модель Ollama, ключ не нужен.")

        provider_combo.bind("<<ComboboxSelected>>", lambda _e: update_provider_view())
        update_provider_view()

        def save_settings() -> None:
            selected_provider = provider_map.get(provider_var.get(), DEFAULT_AI_PROVIDER)
            selected_theme_id = selected_theme_var.get()
            AI_AGENT.update_settings(
                provider=selected_provider,
                api_key=api_entry.get(),
                model=model_entry.get() or DEFAULT_OPENAI_MODEL,
                base_url=base_url_entry.get() or DEFAULT_OPENAI_BASE_URL,
                ollama_model=ollama_model_entry.get() or DEFAULT_OLLAMA_MODEL,
                ollama_base_url=ollama_url_entry.get() or DEFAULT_OLLAMA_BASE_URL,
            )
            selected_microphone_id = microphone_map.get(microphone_var.get())
            self.save_microphone_device_id(selected_microphone_id)
            self.assistant.update_tts_settings(
                voice_id=voice_map.get(voice_var.get(), ""),
                rate=rate_var.get(),
                volume=volume_var.get() / 100,
            )
            self.save_theme_id(selected_theme_id)
            self.write_log("Система", "Настройки обновлены.")
            if selected_microphone_id is None:
                self.write_log("Система", "Микрофон: системное устройство по умолчанию.")
            else:
                self.write_log("Система", f"Микрофон: устройство {selected_microphone_id}.")
            if self.running:
                self.write_log("Система", "Новый микрофон применится после перезапуска голосового режима.")
            self.write_log("Система", f"Голос: темп {rate_var.get()}, громкость {volume_var.get()}%.")
            if AI_AGENT.provider == "ollama":
                self.write_log("Система", f"ИИ активен (Ollama): {AI_AGENT.ollama_model}")
            elif AI_AGENT.enabled:
                self.write_log("Система", f"ИИ активен (OpenAI): {AI_AGENT.model}")
            else:
                self.write_log("Система", "ИИ отключен (API key пустой).")
            self.write_log("Система", f"Тема: {THEMES[selected_theme_id]['label']}.")
            window.destroy()

        cancel_btn = ttk.Button(btns, text="Отмена", style="Ghost.TButton", command=window.destroy)
        cancel_btn.pack(side=tk.RIGHT)

        save_btn = ttk.Button(btns, text="Сохранить", style="Accent.TButton", command=save_settings)
        save_btn.pack(side=tk.RIGHT, padx=(0, 8))


def main() -> None:
    root = tk.Tk()
    _app = HubGUI(root)
    root.mainloop()


AssistantGUI = HubGUI


if __name__ == "__main__":
    main()

