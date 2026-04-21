from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import tkinter as tk
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from PIL import ImageGrab


PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from gui import HubGUI  # noqa: E402

DOCS_DIR = PROJECT_DIR / "docs"
SCREENSHOT_DIR = DOCS_DIR / "screenshots"
DOCX_PATH = DOCS_DIR / "Holy Hub - инструкция для самых чайников.docx"


def pump(root: tk.Tk, seconds: float = 0.8) -> None:
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.05)


def capture_window(widget: tk.Misc, path: Path) -> None:
    widget.update_idletasks()
    x = widget.winfo_rootx()
    y = widget.winfo_rooty()
    width = widget.winfo_width()
    height = widget.winfo_height()
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height))
    image.save(path)


def make_screenshots() -> dict[str, Path]:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    root = tk.Tk()
    root.geometry("1440x900+80+40")
    root.update()
    app = HubGUI(root)
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)
    pump(root, 1.0)
    root.attributes("-topmost", False)

    captures: dict[str, Path] = {}
    screens = [
        ("main", "hub", "01_main.png"),
        ("profiles", "profiles", "02_profiles.png"),
        ("music", "music", "03_music.png"),
        ("zapret", "zapret", "04_zapret.png"),
        ("vpn", "vpn", "05_vpn.png"),
    ]
    for key, app_id, filename in screens:
        app.show_app(app_id)
        pump(root, 1.1)
        path = SCREENSHOT_DIR / filename
        capture_window(root, path)
        captures[key] = path

    app.open_settings_window()
    pump(root, 0.8)
    settings_window = root.winfo_children()[-1]
    settings_path = SCREENSHOT_DIR / "06_settings.png"
    capture_window(settings_window, settings_path)
    captures["settings"] = settings_path
    settings_window.destroy()

    app.on_close()
    return captures


def add_step(doc: Document, title: str, body: str) -> None:
    doc.add_heading(title, level=2)
    for paragraph in body.strip().split("\n"):
        if paragraph.strip():
            doc.add_paragraph(paragraph.strip())


def add_picture(doc: Document, path: Path, caption: str) -> None:
    doc.add_picture(str(path), width=Inches(6.4))
    paragraph = doc.add_paragraph(caption)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in paragraph.runs:
        run.italic = True
        run.font.size = Pt(9)


def build_document(screenshots: dict[str, Path]) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    doc = Document()

    section = doc.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)

    title = doc.add_heading("Holy Hub: инструкция для самых чайников", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(
        "Это простая памятка: что открыть, куда нажать и чего ожидать. "
        "Если вы не хотите разбираться в коде, читайте только этот документ."
    )

    add_picture(doc, screenshots["main"], "Главный экран Holy Hub.")

    add_step(
        doc,
        "1. Как запустить",
        """
        Самый простой способ: два раза нажмите на файл Holy Hub.vbs.
        Если приложение не запускается или это первый запуск, откройте run_assistant.bat.
        При первом запуске хаб может сам поставить Python, зависимости и модель распознавания речи. Это нормально.
        """,
    )

    add_step(
        doc,
        "2. Главный экран",
        """
        Слева находится боковое меню. Через него открываются разделы хаба.
        Главная страница показывает карточки мини-приложений.
        Сверху слева есть быстрые кнопки для Профилей ПК, Zapret и VPN.
        Если окно уменьшить, интерфейс становится компактнее, но кнопки должны оставаться доступными.
        """,
    )

    add_picture(doc, screenshots["profiles"], "Профили ПК: игры, работа, нагрузка и очистка лишних процессов.")
    add_step(
        doc,
        "3. Профили ПК",
        """
        Режим Игры выключает VPN и включает Zapret.
        Режим Работа выключает Zapret и включает VPN.
        Кнопка Выключить всё лишнее закрывает пользовательские программы, но оставляет важные: сам хаб, SteelSeries, Discord, Telegram Desktop, TgWsProxy, Steam, NVIDIA, Zapret и системные процессы.
        Перед закрытием появится подтверждение. Если сомневаетесь, нажмите Нет.
        В этом же окне видно нагрузку CPU/GPU и проверку на подозрение майнера. Этот блок обновляется сам.
        """,
    )

    add_picture(doc, screenshots["music"], "Музыка: библиотека, поиск, устройство вывода, визуализатор и таймлайн.")
    add_step(
        doc,
        "4. Музыка",
        """
        Список справа - это ваша библиотека. Нажмите один раз на трек, и он сразу начнёт играть.
        Кнопка Play превращается в Пауза, когда трек играет.
        Ползунок снизу перематывает трек.
        Вывод позволяет выбрать устройство воспроизведения: наушники, монитор, SteelSeries Sonar и так далее.
        Основной поиск открывает Telegram Desktop с ботом @mus_vir_bot, а запрос копирует в буфер обмена.
        Archive и YouTube можно выбрать в выпадающем списке поиска.
        """,
    )

    add_picture(doc, screenshots["zapret"], "Zapret: установка и удаление стратегии.")
    add_step(
        doc,
        "5. Zapret",
        """
        Этот раздел управляет папкой 8800 / zapret-discord-youtube.
        Обычно используется стратегия general (ALT10).
        Установить стратегию - включает службу.
        Удалить службы - выключает и удаляет службы Zapret/WinDivert.
        Если не уверены, сначала нажмите Обновить статус и прочитайте, что уже включено.
        """,
    )

    add_picture(doc, screenshots["vpn"], "VPN: запуск V2rayN с нужным профилем.")
    add_step(
        doc,
        "6. VPN",
        """
        Раздел VPN работает с V2rayN.
        Включить VPN: очищает system proxy, выбирает V3 global и включает TUN.
        Отключить VPN: очищает proxy, выключает TUN и останавливает ядра.
        Если что-то пошло не так, нажмите Обновить статус.
        """,
    )

    add_picture(doc, screenshots["settings"], "Настройки: микрофон, голос и ИИ.")
    add_step(
        doc,
        "7. Настройки",
        """
        В настройках выбирается микрофон, голос ассистента и ИИ-провайдер.
        Если Пятница вас не слышит, выберите другой микрофон и нажмите Проверить микрофон.
        Для OpenAI нужен API-ключ. Для Ollama ключ не нужен, но Ollama должна быть установлена отдельно.
        После изменения настроек нажмите Сохранить.
        """,
    )

    add_step(
        doc,
        "8. Голосовой ассистент Пятница",
        """
        Нажмите Старт, затем скажите слово пятница и команду.
        Примеры: пятница открой телеграм, пятница открой дискорд, пятница время.
        Если ИИ думает, сверху появляется плашка Думаю.
        Если голосовой режим мешает, нажмите Стоп.
        """,
    )

    add_step(
        doc,
        "9. Что делать, если страшно нажимать",
        """
        Не нажимайте Установить стратегию, Включить VPN, Отключить VPN и Выключить всё лишнее, если не понимаете, зачем это нужно.
        Безопасные кнопки для знакомства: Музыка, Настройки, Обновить статус, Play, Пауза.
        Если приложение зависло, закройте окно и запустите Holy Hub.vbs снова.
        """,
    )

    doc.add_paragraph("Документ создан автоматически из текущей версии приложения.")
    doc.save(DOCX_PATH)


def main() -> None:
    screenshots = make_screenshots()
    build_document(screenshots)
    print(DOCX_PATH)


if __name__ == "__main__":
    os.chdir(PROJECT_DIR)
    main()
