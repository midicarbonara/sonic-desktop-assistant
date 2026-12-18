# 16-bit Десктопный помощник «Шэдоу» (Shadow Desktop Assistant)

Кроссплатформенный (**Linux** и **Windows**) 16-битный ретро-пиксельный десктопный помощник на **Python + PyQt6** без классического главного окна: поверх всех окон на рабочем столе живёт анимированный **Шэдоу** (30 FPS, 27 пиксельных спрайтов), со встроенным ИИ-чатом (ProxyAPI), конструктором из 8 типов команд, системным треем и трансформацией в **Супер Шэдоу** с 7 Изумрудами Хаоса.

Разработано в рамках курсового проекта по дисциплине «Проектирование программного обеспечения» (СФУ, ИКИТ, группа ЗКИ24-17Б, Люкшин В. С.).

---

## Возможности

- **16-битный живой персонаж (30 FPS, 27 пиксельных кадров):**
  - **Скольжение на реактивных ботинках (Hover-Skate)** по экрану с огненным шлейфом (отключается в меню `» СКОЛЬЗИТЬ ПО ЭКРАНУ`);
  - **Хаос-Контроль:** настоящая телепортация по экрану с циановыми варп-кольцами (самопроизвольно и через ПКМ);
  - **Копьё Хаоса:** энергетическая зарядка и залп золотых пиксельных копий;
  - **Супер Шэдоу:** трансформация с **7 вращающимися по 3D-орбите Изумрудами Хаоса**, левитация над золотой аурой, супер-полёт и золотой Spin-Dash;
  - **Режим ожидания:** скрещённые руки, хмурый взгляд, медитация с энергией Хаоса, зелёный Изумруд в руке и чёрно-алый Spin-Dash;
  - **Масштабирование (60 % – 160 %):** колёсиком мыши прямо над персонажем или через меню, с сохранением позиции и размера.
- **Встроенный ИИ-чат прямо под Шэдоу (ProxyAPI):**
  - Одиночный **клик ЛКМ по Шэдоу** открывает строку `> СПРОСИ У ШЭДОУ...` (`Esc` или повторный клик скрывает её);
  - Работает асинхронно в отдельном потоке `QThread` (интерфейс не зависает), помнит последние 10 сообщений и отвечает в характере Шэдоу;
  - API-ключ хранится локально в `data/settings.json` (в `.gitignore`) и настраивается через **ПКМ → `# НАСТРОИТЬ API-КЛЮЧ`**.
- **55 фирменных реплик Шэдоу без повторов:** двойной клик ЛКМ запускает прыжок Spin-Dash и случайную фразу из колоды.
- **Конструктор и быстрый запуск 8 типов команд (Windows + Linux):**
  - открыть папку (`OPEN_FOLDER` — `os.startfile` / `xdg-open`);
  - открыть файл (`OPEN_FILE` — `os.startfile` / `xdg-open`);
  - открыть сайт в браузере (`OPEN_URL`);
  - запустить программу (`LAUNCH_APP` — `calc`, `firefox`, `gnome-calculator`, `.exe` или бинарник);
  - таймер-напоминание (`REMINDER` — например `5: Перерыв!`);
  - заблокировать экран (`LOCK_PC` — `LockWorkStation` / `loginctl lock-session` / `xdg-screensaver`);
  - перезагрузить ПК (`RESTART` — с подтверждением и отменой);
  - выключить ПК (`SHUTDOWN` — с подтверждением и отменой `shutdown /a` или `shutdown -c`).
- **Системный трей (`QSystemTrayIcon`) и сохранение в JSON** (`data/commands.json`, `data/settings.json`).

---

## Установка и запуск на Linux

### 1. Установите системные зависимости для PyQt6

**Ubuntu / Debian / Linux Mint:**
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip xdg-utils libxcb-cursor0 libgl1 libegl1 libxkbcommon-x11-0
```

**Fedora:**
```bash
sudo dnf install -y python3 python3-pip xdg-utils xcb-util-cursor mesa-libGL libxkbcommon-x11
```

**Arch Linux / Manjaro:**
```bash
sudo pacman -S --needed python python-pip xdg-utils xcb-util-cursor libxkbcommon-x11
```

### 2. Клонируйте репозиторий и запустите в 1 команду

```bash
git clone https://github.com/midicarbonara/sonic-desktop-assistant.git
cd sonic-desktop-assistant
chmod +x run_linux.sh install_linux_desktop.sh
./run_linux.sh
```

Скрипт `run_linux.sh` сам создаст `.venv`, установит `PyQt6`, настроит `QT_QPA_PLATFORM=xcb` на Wayland (чтобы работали перетаскивание, скольжение по экрану и телепорт Хаос-Контроль) и запустит Шэдоу.

### 3. (По желанию) Добавить ярлык в меню приложений Linux

```bash
./install_linux_desktop.sh
```

После этого **«Шэдоу — Десктопный помощник»** появится в обычном меню приложений Ubuntu / GNOME / KDE / XFCE.

> **Примечание для Wayland:** если вы запускаете `python3 main.py` вручную без `run_linux.sh` на сессии Wayland, `main.py` автоматически переключит Qt на `xcb` (XWayland) при наличии `DISPLAY`. Для работы системного трея в GNOME рекомендуется расширение **AppIndicator and KStatusNotifierItem Support**.

---

## Установка и запуск на Windows

```powershell
git clone https://github.com/midicarbonara/sonic-desktop-assistant.git
cd sonic-desktop-assistant
pip install -r requirements.txt
python main.py
```

Либо двойным кликом по файлу `Запустить_Соника.bat`.

---

## Настройка ИИ-чата (ProxyAPI)

1. Нажмите **ПКМ по Шэдоу → `# НАСТРОИТЬ API-КЛЮЧ`**.
2. Вставьте ваш ключ ProxyAPI (`sk-...`) — он сохранится только локально в `data/settings.json` и не попадёт в Git.
3. По умолчанию используется `https://openai.api.proxyapi.ru/v1/chat/completions` и модель `openai/gpt-5.6-luna` (при желании их можно изменить в `data/settings.json`).

## Управление

| Действие | Результат |
|---|---|
| **Одиночный клик ЛКМ** по Шэдоу | Показать / скрыть строку ИИ-чата `> СПРОСИ У ШЭДОУ...` (`Esc` — скрыть) |
| **Двойной клик ЛКМ** по Шэдоу | Прыжок Spin-Dash + случайная фраза из 55 без повторов |
| **Удержание ЛКМ + движение** | Перетащить Шэдоу в любую точку экрана |
| **Колёсико мыши** над Шэдоу | Изменить масштаб персонажа (60 % – 160 %) |
| **ПКМ** по Шэдоу | Контекстное меню (ИИ, Супер Шэдоу, Хаос-Контроль, Копьё Хаоса, команды, трей) |

---

## Паттерны проектирования

1. **Command (Команда)** — абстрактный `BaseCommand` и 8 подклассов в `core/commands.py` (`validate()`, `execute()`).
2. **Factory Method (Фабричный метод)** — `CommandFactory.create()` и `from_dict()` в `core/commands.py`.
3. **Observer (Наблюдатель)** — сигналы и слоты `PyQt6` (`pyqtSignal`), связывающие `CharacterWidget`, `TrayIconManager`, `RunCommandDialog` и фоновый `_AIWorker(QThread)` через `DesktopAssistantApp` (`main.py`).

## Запуск модульных тестов

```bash
python3 -m unittest discover -s tests -v
```
