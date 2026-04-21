# Holy Hub

Интегрированная система личного ассистента с голосовым управлением, поддержкой искусственного интеллекта и мобильным приложением.

## 📋 Описание

**Holy Hub** — это многофункциональная система управления, которая объединяет:

- **Голосовой ассистент "Пятница"** — распознавание речи с использованием Vosk
- **ИИ интеграция** — поддержка OpenAI и Ollama
- **Мобильное приложение** — управление с Android-устройств через Cloudflare Tunnel
- **Утилиты управления** — музыкальные плееры, VPS релеи, профили ПК
- **Веб-интерфейс** — интерактивный GUI на базе Tkinter

## ✨ Основные возможности

### Голосовой ассистент
- Распознавание команд на русском языке (Vosk)
- Синтез речи через pyttsx3
- Выполнение системных команд
- Поиск файлов
- Интеграция с ИИ-моделями для ответов на вопросы

### ИИ Интеграция
- Поддержка **OpenAI API** (GPT-4o-mini и других моделей)
- Поддержка **Ollama** для локальных моделей
- Гибкая конфигурация провайдера

### Мобильный доступ
- Android-приложение HolyHubRemote
- Подключение через Cloudflare Tunnel
- Безопасный доступ через GitHub токены

### Дополнительные компоненты
- Music Player Manager — управление воспроизведением
- VPS Music Relay — трансляция музыки на VPS
- PC Profiles Manager — управление профилями ПК
- Relay Server — промежуточный сервер для подключения

## 🔧 Требования

- **Python 3.8+**
- **Windows/Linux** (проверено на Windows)
- **Микрофон** для голосового ввода
- **Интернет-соединение** для ИИ-интеграции

### Зависимости Python

```
vosk==0.3.45              # Распознавание речи
sounddevice==0.4.7        # Захват аудио
pyttsx3==2.90             # Синтез речи
imageio-ffmpeg==0.6.0     # Обработка видео
python-docx==1.2.0        # Работа с документами Word
pillow==12.2.0            # Обработка изображений
```

## 📦 Установка

### 1. Клонирование репозитория

```bash
git clone <repository-url>
cd project
```

### 2. Создание виртуального окружения (рекомендуется)

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/macOS
source venv/bin/activate
```

### 3. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 4. Загрузка модели Vosk (опционально)

Модель речи автоматически ищется в папке `models/vosk-model-small-ru-0.22/`.

Если её нет, загрузите с [https://alphacephei.com/vosk/models](https://alphacephei.com/vosk/models):

```bash
# Установите переменную окружения (или отредактируйте assistant_settings.json)
set VOSK_MODEL_PATH=path/to/model
```

## ⚙️ Конфигурация

### Основной файл конфигурации: `assistant_settings.json`

```json
{
  "openai_api_key": "ваш-ключ-api",
  "openai_model": "gpt-4o-mini",
  "openai_base_url": "https://api.openai.com/v1",
  "ai_provider": "ollama",
  "ollama_model": "minimax-m2.7:cloud",
  "ollama_base_url": "http://127.0.0.1:11434",
  "microphone_device_id": 5,
  "tts_voice_id": "HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Speech\\Voices\\Tokens\\TTS_MS_RU-RU_IRINA_11.0",
  "tts_rate": 190,
  "tts_volume": 0.74,
  "theme_id": "dark_neutral_soft_red",
  "github_mobile_token": "ваш-токен",
  "github_mobile_url": "https://ваш-url.trycloudflare.com",
  "vps_relay_url": "http://ваш-vps:8788",
  "vps_relay_secret": "ваш-секрет"
}
```

#### Описание параметров конфигурации

**ИИ провайдер и модели:**
- `ai_provider` — выберите `"openai"` или `"ollama"`
- `openai_api_key` — ваш API ключ с сайта platform.openai.com
- `openai_model` — модель: `"gpt-4o"`, `"gpt-4o-mini"`, `"gpt-3.5-turbo"`
- `openai_base_url` — стандартно `"https://api.openai.com/v1"`
- `ollama_base_url` — адрес вашего Ollama сервера (локально: `"http://127.0.0.1:11434"`)
- `ollama_model` — модель: `"minimax-m2.7:cloud"`, `"llama2"`, `"mistral"`, `"neural-chat"`

**Микрофон и синтез речи:**
- `microphone_device_id` — номер вашего микрофона (найти: `python -c "import sounddevice; print(sounddevice.query_devices())"`)
- `tts_voice_id` — ID голоса Windows (для синтеза русской речи)
- `tts_rate` — скорость речи в диапазоне 75-300 (по умолчанию 190)
- `tts_volume` — громкость от 0.0 до 1.0 (по умолчанию 0.74)

**Мобильное приложение:**
- `github_mobile_token` — токен GitHub для синхронизации
- `github_mobile_url` — URL доступа через Cloudflare Tunnel
- `vps_relay_url` — адрес VPS для трансляции музыки
- `vps_relay_secret` — секретный ключ для релей сервера

**Интерфейс:**
- `theme_id` — тема оформления GUI

### Переменные окружения

Можно задавать настройки через переменные окружения (приоритет выше):

```bash
# Linux/macOS
export VOSK_MODEL_PATH="/path/to/model"
export OPENAI_API_KEY="sk-..."
export OPENAI_MODEL="gpt-4o-mini"
export OLLAMA_BASE_URL="http://127.0.0.1:11434"
export OLLAMA_MODEL="minimax-m2.7:cloud"

# Windows (PowerShell)
$env:VOSK_MODEL_PATH="C:\path\to\model"
$env:OPENAI_API_KEY="sk-..."
```

| Переменная | Назначение | По умолчанию |
|-----------|-----------|------------|
| `VOSK_MODEL_PATH` | Путь к модели Vosk | `models/vosk-model-small-ru-0.22/` |
| `OPENAI_API_KEY` | API ключ OpenAI | - |
| `OPENAI_MODEL` | Модель OpenAI | `gpt-4o-mini` |
| `OPENAI_BASE_URL` | URL API OpenAI | `https://api.openai.com/v1` |
| `OLLAMA_BASE_URL` | URL Ollama | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | Модель Ollama | `llama3.2:3b` |

## 🚀 Использование

### Запуск основного интерфейса

```bash
python gui.py
```

### Запуск только голосового ассистента

```bash
python assistant.py
```

### Запуск Hub'а

```bash
python hub.py
```

### Запуск через батник (Windows)

```bash
run_assistant.bat
```

### Или через PowerShell скрипт

```powershell
.\bootstrap.ps1
```

## 📁 Структура проекта

```
project/
├── assistant.py              # Ядро голосового ассистента
├── gui.py                   # GUI на Tkinter
├── hub.py                   # Реестр и управление приложениями
├── mobile_music_server.py   # Сервер для мобильного управления
├── music_player_manager.py  # Управление плеером
├── vps_music_relay.py       # Релей музыки для VPS
├── pc_profiles_manager.py   # Управление профилями ПК
├── relay_server.py          # Промежуточный сервер
├── cloudflare_tunnel.py     # Интеграция с Cloudflare Tunnel
├── zapret_manager.py        # Управление Zapret
├── v2rayn_manager.py        # Управление V2RayN
├── github_mobile_link.py    # Синхронизация через GitHub
├── assistant_settings.json  # Файл конфигурации
├── requirements.txt         # Зависимости Python
├── bootstrap.ps1            # PowerShell скрипт загрузки
├── run_assistant.bat        # Батник для запуска
├── models/                  # Модели (Vosk)
├── mobile_android/          # Android приложение
│   └── HolyHubRemote/
├── docs/                    # Документация
├── assets/                  # Ресурсы и медиа
└── tools/                   # Утилиты и генераторы
```

## 🎤 Команды голосового ассистента

Ассистент активируется произнесением **"Пятница"** (и его вариантов).

Поддерживаемые команды:
- Открытие приложений
- Поиск файлов 
- Выполнение системных команд
- Вопросы в ИИ   
- Управление музыкой
- И другие...

## 🔌 API Интеграции

### OpenAI
```python
export OPENAI_API_KEY="sk-..."
export OPENAI_MODEL="gpt-4o-mini"
```

### Ollama (локально)
Убедитесь, что Ollama запущена:
```bash
ollama serve
ollama pull minimax-m2.7:cloud
```

## 📱 Мобильное приложение

Android-приложение находится в папке `mobile_android/HolyHubRemote/`.

### Сборка APK
```bash
cd mobile_android/HolyHubRemote
gradle assembleDebug
```

## 🐛 Устранение проблем

### Микрофон не работает

**Проблема:** Ассистент не слышит или микрофон не инициализируется.

**Решение:**

1. Найдите ID вашего микрофона:
```bash
python -c "import sounddevice; print(sounddevice.query_devices())"
```

2. Обновите `microphone_device_id` в `assistant_settings.json`

3. Проверьте, что микрофон включен в системных параметрах Windows/Linux

4. Тестируйте с помощью GUI (запустите `python gui.py` и выберите микрофон)

### Распознавание не работает

**Проблема:** "Пятница" не реагирует на команды или говорит "не узнал".

**Решение:**

1. **Проверьте модель Vosk:**
```bash
ls models/vosk-model-small-ru-0.22/
# Должны быть папки: am, conf, graph, ivector
```

Если модели нет, загрузите: [https://alphacephei.com/vosk/models](https://alphacephei.com/vosk/models)

2. **Увеличьте громкость микрофона** в системных параметрах

3. **Попробуйте тестировать в тихом месте** (Vosk чувствителен к шуму)

4. **Проверьте логи:**
```bash
python gui.py 2>&1 | grep -i "vosk\|recogn"
```

### ИИ не отвечает

**Проблема:** Ассистент не получает ответы от ИИ или возвращает ошибку.

**Решение для OpenAI:**

1. **Проверьте API ключ:**
```bash
python -c "
import openai
openai.api_key = 'ваш-ключ'
try:
    resp = openai.ChatCompletion.create(
        model='gpt-4o-mini',
        messages=[{'role': 'user', 'content': 'test'}]
    )
    print('✓ OpenAI подключен')
except Exception as e:
    print(f'✗ Ошибка: {e}')
"
```

2. **Проверьте баланс** на account.openai.com

3. **Убедитесь в интернет-соединении**

**Решение для Ollama:**

1. **Убедитесь, что Ollama запущена:**
```bash
ollama serve
```

2. **Загрузите модель:**
```bash
ollama pull minimax-m2.7:cloud
# или
ollama pull llama2
```

3. **Проверьте подключение:**
```bash
curl http://127.0.0.1:11434/api/tags
```

### GUI не запускается

**Проблема:** `python gui.py` вызывает ошибку или зависает.

**Решение:**

1. **Проверьте зависимости:**
```bash
pip install -r requirements.txt --upgrade
```

2. **Проверьте Python версию:**
```bash
python --version  # Должна быть 3.8+
```

3. **На Linux может потребоваться:**
```bash
sudo apt-get install python3-tk
```

4. **Запустите с отладкой:**
```bash
python -u gui.py
```

### Туннель Cloudflare не подключается

**Проблема:** Мобильное приложение не может подключиться через Cloudflare Tunnel.

**Решение:**

1. **Проверьте, запущен ли туннель:**
```bash
cloudflared tunnel run holy-hub
```

2. **Проверьте конфигурацию:**
```bash
cat ~/.cloudflared/config.yml
```

3. **Проверьте URL в мобильном приложении:**
```json
{
  "github_mobile_url": "https://hub.yourdomain.com"
}
```

4. **Проверьте DNS:**
```bash
ping hub.yourdomain.com
```

### Музыка не воспроизводится

**Проблема:** Music Player Manager не работает или не находит плеер.

**Решение:**

1. **Убедитесь, что плеер установлен** (Windows Media Player, VLC, Spotify и т.д.)

2. **Проверьте пути в конфигурации**

3. **Перезагрузите Music Player Manager:**
```bash
python music_player_manager.py
```

### VPS Relay не подключается

**Проблема:** Не может подключиться к VPS серверу для трансляции музыки.

**Решение:**

1. **Проверьте URL и секрет:**
```bash
curl -X POST http://157.22.195.178:8788/ping \
  -H "Authorization: Bearer holyhub-relay-change-me"
```

2. **Убедитесь, что VPS online** и порт 8788 доступен

3. **Проверьте firewall**

### Слишком медленно распознаёт

**Проблема:** Задержка между произнесением команды и ответом слишком большая.

**Решение:**

1. **Используйте более быструю модель Ollama:**
```bash
ollama pull neural-chat  # Быстрая и лёгкая
```

2. **Уменьшите размер модели** (используйте quantized версии)

3. **Выключите логирование** для экономии ресурсов

4. **Проверьте CPU/RAM использование:**
```bash
# Windows
tasklist | findstr python

# Linux
ps aux | grep python
```

### Много ошибок в логах

**Решение:**

1. **Удалите старые логи:**
```bash
rm assistant.log  # Linux
del assistant.log  # Windows
```

2. **Увеличьте log level** для более подробной информации:
```python
logging.basicConfig(level=logging.DEBUG)
```

3. **Проверьте права доступа** к файлам и папкам

### Проблема: "VOSK_MODEL_PATH not found"

**Решение:**

```bash
# Убедитесь, что папка существует
ls models/vosk-model-small-ru-0.22/

# Или скачайте модель с https://alphacephei.com/vosk/models
# И распакуйте в models/

# Или установите переменную окружения
export VOSK_MODEL_PATH="$(pwd)/models/vosk-model-small-ru-0.22"
python gui.py
```

### Проблема: "ModuleNotFoundError: No module named 'vosk'"

**Решение:**

```bash
# Убедитесь, что активировано виртуальное окружение
source venv/bin/activate  # Linux/macOS
# или
venv\Scripts\activate     # Windows

# Переустановите зависимости
pip install -r requirements.txt

# Если всё ещё не работает
pip uninstall vosk
pip install vosk==0.3.45
```

### Получить помощь

Если проблема не решена:

1. **Проверьте логи:**
```bash
tail -f assistant.log
```

2. **Попробуйте запустить компонент отдельно с отладкой:**
```bash
python -c "from assistant import VoiceAssistant; ai = VoiceAssistant(); print('OK')"
```

3. **Проверьте GitHub Issues** репозитория

4. **Создайте новую Issue** с описанием проблемы и логами

## 📝 Лицензия

Этот проект создан для личного использования.

## 👤 Автор

Holy Hub - личный проект ассистента

---

## 🌟 Примеры использования

### Пример 1: Простой запрос к ИИ

```bash
# Запустите GUI
python gui.py

# Скажите в микрофон
"Пятница, что такое машинное обучение?"

# Ассистент ответит голосом через ИИ
```

### Пример 2: Поиск файла

```
"Пятница, найди документ с названием договор"
# Ассистент выведет результаты поиска
```

### Пример 3: Управление музыкой

```
"Пятница, включи плейлист джаз"
"Пятница, следующий трек"
"Пятница, громче"
```

### Пример 4: Выполнение команды

```
"Пятница, открой notepad"
"Пятница, выключи компьютер через 30 минут"
```

---

## 📊 Сравнение ИИ провайдеров

| Параметр | OpenAI | Ollama |
|---------|--------|--------|
| **Стоимость** | Платная | Бесплатная |
| **Скорость** | Средняя | Зависит от ПК |
| **Качество** | Высокое | Среднее-высокое |
| **Интернет** | Требуется | Не требуется |
| **Размер модели** | Облако | 3-70GB |
| **Приватность** | Данные на серверах | Локально |
| **Для начинающих** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Для продвинутых** | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |

**Рекомендация:** Начните с OpenAI (бесплатно попробуете), потом перейдите на Ollama если нужна приватность.

---

## 🚀 Советы для оптимизации

### Ускорить распознавание
1. Используйте более быструю модель Vosk (если доступна)
2. Говорите чётко и в микрофон
3. Уменьшите фоновый шум

### Улучшить качество ответов ИИ
1. Используйте `gpt-4o` вместо `gpt-4o-mini` (платно)
2. Уточняйте вопросы ассистенту
3. Добавьте контекст в команды

### Снизить потребление ресурсов
1. Отключите логирование в продакшене
2. Используйте `gpt-4o-mini` вместо `gpt-4`
3. Закрывайте неиспользуемые приложения
4. Используйте quantized модели Ollama

### Улучшить приватность
1. Перейдите с OpenAI на Ollama
2. Отключите отправку данных в облако
3. Используйте локальные модели

---

## 📖 Для разработчиков

### Структура основного кода

```python
# assistant.py - основной класс
class VoiceAssistant:
    def __init__(self):
        # Инициализация компонентов
        self.model = Model(model_path)
        self.recognizer = KaldiRecognizer(model, 16000)
        self.engine = pyttsx3.init()
        
    def recognize_speech(self):
        # Распознавание речи через Vosk
        return recognized_text
        
    def process_command(self, text):
        # Обработка команды
        return result
        
    def synthesize_speech(self, text):
        # Синтез речи через pyttsx3
        
    def query_ai(self, prompt):
        # Запрос в ИИ (OpenAI или Ollama)
        return ai_response
```

### API Vosk

```python
from vosk import Model, KaldiRecognizer
import json

model = Model("models/vosk-model-small-ru-0.22")
recognizer = KaldiRecognizer(model, 16000)

# Распознавание
recognizer.AcceptWaveform(audio_data)
result = json.loads(recognizer.Result())
text = result['result']  # or result['partial']
```

### API OpenAI

```python
import openai

response = openai.ChatCompletion.create(
    model="gpt-4o-mini",
    messages=[
        {"role": "user", "content": "Привет"}
    ]
)
answer = response.choices[0].message['content']
```

### API Ollama

```python
import requests

response = requests.post(
    'http://127.0.0.1:11434/api/generate',
    json={
        'model': 'minimax-m2.7:cloud',
        'prompt': 'Привет',
        'stream': False
    }
)
answer = response.json()['response']
```

---

## 📚 Дополнительные ресурсы

### Документация библиотек
- [Vosk Documentation](https://alphacephei.com/vosk/) - распознавание речи
- [OpenAI API](https://platform.openai.com/docs) - облачное ИИ
- [Ollama Documentation](https://ollama.ai) - локальное ИИ
- [pyttsx3 Documentation](https://pyttsx3.readthedocs.io/) - синтез речи

### Модели
- [Vosk Models](https://alphacephei.com/vosk/models) - русские модели речи
- [Ollama Models Library](https://ollama.ai/library) - открытые модели ИИ
- [OpenAI Models](https://platform.openai.com/docs/models) - коммерческие модели

### Утилиты и инструменты
- [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/) - туннель для удалённого доступа
- [Android Studio](https://developer.android.com/studio) - разработка Android
- [Gradle](https://gradle.org/) - система сборки

---

## 📞 Поддержка

Для вопросов и предложений:
1. Проверьте документацию в папке `docs/`
2. Посмотрите раздел "Устранение проблем" выше
3. Посмотрите подробные гайды ниже

### 🎯 Гайд: Первый запуск

#### Шаг 1: Подготовка системы

```bash
# Убедитесь, что установлен Python 3.8+
python --version

# Обновите pip
python -m pip install --upgrade pip
```

#### Шаг 2: Клонирование и установка

```bash
# Клонируйте репозиторий
git clone <repository-url>
cd project

# Создайте виртуальное окружение
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/macOS

# Установите зависимости
pip install -r requirements.txt
```

#### Шаг 3: Загрузка модели Vosk

```bash
# Модель уже находится в models/vosk-model-small-ru-0.22/
# Если её нет, скачайте отсюда:
# https://alphacephei.com/vosk/models
```

#### Шаг 4: Конфигурация

Откройте `assistant_settings.json` и заполните:
- `microphone_device_id` — ID вашего микрофона
- `tts_voice_id` — ID голоса (для Windows)
- `ai_provider` — выберите `openai` или `ollama`

#### Шаг 5: Запуск

```bash
# Запустите GUI
python gui.py
```

---

### 🎙️ Гайд: Конфигурация голосового ввода

#### Проверка микрофонов

```bash
# Найдите ID микрофона
python -c "import sounddevice; print(sounddevice.query_devices())"
```

Пример вывода:
```
0: Built-in Microphone
  Channels: mono; Samplerate: 44100Hz
[...]
5: USB Headphones
  Channels: stereo; Samplerate: 48000Hz
  <<<< Current device
```

**Важно:** Ищите устройство с "Microphone" в названии, обновите `microphone_device_id` в `assistant_settings.json`.

#### Настройка громкости и скорости

```json
{
  "tts_rate": 150,      // Скорость речи (75-300)
  "tts_volume": 0.92,   // Громкость (0.0-1.0)
}
```

- **Увеличьте** `tts_rate` если говорит слишком медленно
- **Уменьшите** `tts_volume` если слишком громко

#### Выбор голоса (Windows)

```json
{
  "tts_voice_id": "HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Speech\\Voices\\Tokens\\TTS_MS_RU-RU_IRINA_11.0"
}
```

Доступные голоса:
- `TTS_MS_RU-RU_IRINA_11.0` — женский голос Ирина
- Другие голоса Windows доступны в реестре

---

### 🤖 Гайд: Интеграция ИИ

#### Вариант 1: OpenAI (облачный)

**Шаг 1:** Получите API ключ на [https://platform.openai.com/api-keys](https://platform.openai.com/api-keys)

**Шаг 2:** Заполните `assistant_settings.json`

```json
{
  "ai_provider": "openai",
  "openai_api_key": "sk-proj-ваш-ключ...",
  "openai_model": "gpt-4o-mini",
  "openai_base_url": "https://api.openai.com/v1"
}
```

**Шаг 3:** Проверьте подключение

```bash
python -c "import openai; print('OK')"
```

**Доступные модели:**
- `gpt-4o` — самая мощная (дорого)
- `gpt-4o-mini` — хороший баланс (рекомендуется)
- `gpt-3.5-turbo` — дешёвая, быстрая

**Стоимость примерно:**
- `gpt-4o-mini`: $0.15 за 1M токенов
- `gpt-4`: $30 за 1M токенов

#### Вариант 2: Ollama (локально, бесплатно)

**Шаг 1:** Установите Ollama с [https://ollama.ai](https://ollama.ai)

**Шаг 2:** Запустите Ollama

```bash
ollama serve
```

**Шаг 3:** Загрузите модель

```bash
# Быстрая модель (5GB)
ollama pull minimax-m2.7:cloud

# Или другие варианты
ollama pull llama2
ollama pull mistral
ollama pull neural-chat
```

**Шаг 4:** Конфигурируйте

```json
{
  "ai_provider": "ollama",
  "ollama_base_url": "http://127.0.0.1:11434",
  "ollama_model": "minimax-m2.7:cloud"
}
```

**Шаг 5:** Проверьте

```bash
python -c "import requests; r = requests.get('http://127.0.0.1:11434/api/tags'); print(r.json())"
```

**Рекомендуемые модели:**
- `minimax-m2.7:cloud` — хороший баланс
- `llama2` — популярная, мощная
- `neural-chat` — оптимизирована для диалогов
- `mistral` — быстрая, хорошая логика

---

### 🎵 Гайд: Управление музыкой

#### Запуск Music Player Manager

```bash
python music_player_manager.py
```

Этот компонент управляет:
- Воспроизведением музыки
- Плейлистами
- Громкостью
- Переключением треков

#### Команды через ассистент

```
"Пятница, включи музыку"
"Пятница, включи плейлист Summer"
"Пятница, следующий трек"
"Пятница, громче"
"Пятница, тише"
```

#### VPS Music Relay

Для трансляции музыки на сервер:

```bash
python vps_music_relay.py
```

Конфигурация в `assistant_settings.json`:

```json
{
  "vps_relay_url": "http://157.22.195.178:8788",
  "vps_relay_secret": "holyhub-relay-change-me"
}
```

---

### 📱 Гайд: Мобильное приложение

#### Настройка подключения через Cloudflare Tunnel

**Шаг 1:** Установите Cloudflare Tunnel

```bash
# Скачайте отсюда: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
```

**Шаг 2:** Авторизуйтесь

```bash
cloudflared login
```

**Шаг 3:** Создайте туннель

```bash
cloudflared tunnel create holy-hub
```

**Шаг 4:** Конфигурируйте

```bash
# Отредактируйте ~/.cloudflared/config.yml
```

Пример:
```yaml
tunnel: holy-hub
credentials-file: /path/to/cert.json

ingress:
  - hostname: hub.yourdomain.com
    service: http://localhost:8888
  - service: http_status:404
```

**Шаг 5:** Запустите туннель

```bash
cloudflared tunnel run holy-hub
```

**Шаг 6:** Обновите конфигурацию в приложении

```json
{
  "github_mobile_url": "https://hub.yourdomain.com"
}
```

#### Синхронизация через GitHub Gist

**Шаг 1:** Создайте личный токен на [https://github.com/settings/tokens](https://github.com/settings/tokens)

Нужны права: `gist`

**Шаг 2:** Создайте Gist вручную на [https://gist.github.com](https://gist.github.com)

**Шаг 3:** Заполните конфигурацию

```json
{
  "github_mobile_token": "ghp_...",
  "github_mobile_gist_id": "ваш-id",
  "github_mobile_raw_url": "https://gist.githubusercontent.com/.../raw/..."
}
```

**Шаг 4:** Запустите синхронизацию

```bash
python github_mobile_link.py
```

---

### 🖥️ Гайд: Управление профилями ПК

#### Что такое профили?

Профили — это наборы настроек (тема, приложения, запуски команд).

#### Запуск менеджера

```bash
python pc_profiles_manager.py
```

#### Примеры команд

```
"Пятница, загрузи профиль Work"
"Пятница, загрузи профиль Gaming"
"Пятница, сохрани текущий профиль как MyProfile"
```

#### Структура профиля

```json
{
  "name": "Gaming",
  "theme": "dark",
  "apps": ["steam.exe", "discord.exe"],
  "commands": ["set volume 100"]
}
```

---

### 🔌 Гайд: Relay Server (промежуточный сервер)

Используется для подключения между ПК и VPS.

#### Запуск локального релей-сервера

```bash
python relay_server.py
```

По умолчанию слушает на `http://localhost:8888`

#### Конфигурация

```python
# relay_server.py
HOST = "0.0.0.0"
PORT = 8888
SECRET = "holyhub-relay-change-me"
```

#### Использование

```bash
# Отправить команду
curl -X POST http://localhost:8888/command \
  -H "Authorization: Bearer holyhub-relay-change-me" \
  -d '{"command": "open notepad"}'
```

---

### 🛠️ Гайд: Управление утилитами

#### V2RayN Manager

Для управления VPN подключением:

```bash
python v2rayn_manager.py
```

Команды:
```
"Пятница, включи VPN"
"Пятница, отключи VPN"
"Пятница, переключи сервер"
```

#### Zapret Manager

Для управления обходом блокировок:

```bash
python zapret_manager.py
```

---

### 💻 Гайд: Разработка собственных команд

#### Структура команды

Откройте `assistant.py` и найдите раздел обработки команд.

**Пример добавления команды:**

```python
def handle_command(command_text):
    """Обработка команд"""
    
    if "моя команда" in command_text:
        # Ваша логика здесь
        result = my_custom_function()
        return result
    
    # Остальные команды...
```

#### Добавление в Hub

Откройте `hub.py`:

```python
def create_default_registry():
    registry = HubRegistry()
    registry.register(
        HubApp(
            app_id="my_app",
            title="Моё приложение",
            subtitle="Описание",
            description="Полное описание...",
            category="custom",
            status="ready",
        )
    )
```

#### Тестирование

```bash
python -c "
from assistant import VoiceAssistant
ai = VoiceAssistant()
result = ai.process_command('моя команда')
print(result)
"
```

---

### 🧪 Гайд: Логирование и отладка

#### Включение детального логирования

Добавьте в начало `assistant.py`:

```python
import logging

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('assistant.log'),
        logging.StreamHandler()
    ]
)
```

#### Проверка логов

```bash
tail -f assistant.log  # Linux/macOS
Get-Content -Tail 50 assistant.log  # Windows PowerShell
```

#### Отладка микрофона

```bash
python -c "
import sounddevice as sd
import numpy as np

def test_mic(device_id=5, duration=3):
    print(f'Записываем {duration}сек с микрофона {device_id}...')
    recording = sd.rec(
        int(16000 * duration),
        samplerate=16000,
        channels=1,
        device=device_id
    )
    sd.wait()
    print('Запись завершена')
    return recording

audio = test_mic()
"
```

#### Отладка ИИ

```bash
# Проверка OpenAI
python -c "
import openai
openai.api_key = 'ваш-ключ'
response = openai.ChatCompletion.create(
    model='gpt-4o-mini',
    messages=[{'role': 'user', 'content': 'Привет'}]
)
print(response.choices[0].message['content'])
"

# Проверка Ollama
python -c "
import requests
resp = requests.post(
    'http://127.0.0.1:11434/api/generate',
    json={
        'model': 'minimax-m2.7:cloud',
        'prompt': 'Привет'
    }
)
print(resp.json())
"
```

---

### 🚀 Гайд: Сборка APK для Android

#### Предварительные требования

- Android SDK установлен в `tools/android-sdk/`
- Gradle установлен в `tools/gradle-8.10.2/`
- JDK 11+

#### Шаги сборки

```bash
cd mobile_android/HolyHubRemote

# Очистка старых сборок
gradle clean

# Сборка Debug APK
gradle assembleDebug

# Или Release APK (требует подписи)
gradle assembleRelease

# APK будет в: app/build/outputs/apk/
```

#### Установка на устройство

```bash
# Найдите APK файл
adb install app/build/outputs/apk/debug/app-debug.apk

# Или используйте Android Studio
```

---

### 📊 Гайд: Мониторинг и оптимизация

#### Проверка использования ресурсов

```bash
# Во время работы ассистента:
python -c "
import psutil
import time

process = psutil.Process()
while True:
    print(f'CPU: {process.cpu_percent()}% | RAM: {process.memory_info().rss / 1024 / 1024:.2f}MB')
    time.sleep(1)
"
```

#### Оптимизация памяти

Если ассистент использует слишком много памяти:

1. Уменьшите размер буфера аудио
2. Оптимизируйте размер модели Vosk
3. Используйте меньшую модель ИИ

#### Оптимизация скорости

1. Используйте `gpt-4o-mini` вместо `gpt-4`
2. Используйте `minimax-m2.7:cloud` вместо больших моделей
3. Кэшируйте результаты распознавания

---

## 📞 Поддержка

Для вопросов и предложений проверьте документацию в папке `docs/`.

