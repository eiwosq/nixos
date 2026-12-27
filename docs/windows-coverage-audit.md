# Windows → NixOS coverage audit

> **Historical snapshot — not the current implementation status.** This audit was produced from an earlier repository revision (cfcadabda8f180de7ecba28201ab577463058db0) and predates later commits that added Git Key, Google Drive and other active modules. Do not use its "state in NixOS" claims as current facts. For current implementation status, active imports and remaining work, read the repository-root [PROJECT_STATUS.md](../PROJECT_STATUS.md). This document remains useful only as a Windows source-coverage inventory.


**Дата аудита:** 2026-12-27  
**Результат:** инвентаризационная сверка; конфигурация NixOS этим документом не изменяется.  
**Проект NixOS:** main, исходный HEAD cfcadabda8f180de7ecba28201ab577463058db0.  
**Источник Windows:** eiwosq/windows-backups, main, HEAD d58fde39e09f8ad9379564dcd93d030fe0343f7d.

## 1. Область и метод

Сверены четыре разных источника Windows, которые нельзя считать одним и тем же списком:

1. Профиль MainPC из ProgramsSetup-v16.1 — 24 выбранные программы, три личных инструмента, toolchain GCC/Clang/MSYS2 и автозапуск.
2. Packages-Lock.json — 64 записи WinGet/Microsoft Store. Этот список шире MainPC и содержит системные runtime-зависимости, компоненты Windows и дополнительные программы.
3. Каталог Apps — 28 каталогов приложений и примерно 2 307 файлов настроек/данных по существующему аудиту источника.
4. Остальные файлы резервной копии: WSL, Zsh, PowerShell 7, Oh My Posh, Windhawk, PowerToys, Explorer pins, тема, обои, шрифты, скрипты и настройки системы.

В NixOS проверялся именно активный профиль workstation: flake → hosts/audit → modules/workstation.nix → home/workstation.nix и импортируемые им Home Manager-модули. Наличие файла в репозитории не считается наличием функции в проектируемой системе: например, home/media.nix и home/storage.nix существуют, но не импортированы активным профилем.

Для сверки используются пять статусов:
- **Есть в активном профиле** — конфигурация подключена к целевому workstation-профилю.
- **Частично** — реализована часть поведения или перенесены только некоторые настройки.
- **Есть в репозитории, но не активировано** — код/настройки находятся в неимпортируемом модуле.
- **Нет / исключено** — соответствующей функции в активном профиле нет либо она сознательно отклонена.
- **Требует проверки** — код присутствует, но физическое устройство, интерактивный сценарий или совместимость не проверены.

Декларативное описание не означает, что приложение уже собиралось или проверялось в работающей системе.

## 2. Общий вывод

**Базовая рабочая среда и значительная часть повседневных инструментов уже представлены в активном NixOS-профиле. Полного покрытия Windows-системы пока нет.**

Самые крупные разрывы — мультимедиа и хранение данных. Для них модули уже лежат в репозитории, но не подключены к активному профилю. Поэтому их наличие в исходниках не следует принимать за готовность NixOS.

Особенно важно:
- MPD/rmpc, OBS Studio, GIMP, Shotcut, Parabolic и yt-dlp находятся в неактивном home/media.nix.
- Syncthing, VeraCrypt и qBittorrent находятся в неактивном home/storage.nix.
- home/storage.nix также назначает архивы Xarchiver, что противоречит утвержденному требованию оставить Yazi единственным файловым и архивным интерфейсом. Этот модуль нельзя просто импортировать без очистки.
- У Google Drive нет аналога в активном профиле.
- Не перенесены некоторые функции PowerToys, Explorer favorites и личные Windows-инструменты.
- У Git нет менеджера профилей идентичностей и SSH-ключей; VS Code перенесен не полностью.
- Декларативная реализация еще не равна готовой системе: отсутствуют полноценная проверка Nix и приемка на физическом оборудовании.

## 3. Сверка выбранного профиля MainPC

| Windows-программа / функция | Состояние в NixOS | Комментарий |
|---|---|---|
| Git | Частично | Git и Delta включены. Менеджер Git-профилей с переключением имени, email и SSH-ключа отсутствует. |
| Visual Studio Code | Частично | Активен, 33 расширения задекларированы. Перенос исходных настроек и привязок клавиш не завершен полностью; сборка и рабочие сценарии не проверены. |
| ShareX | Частично / замена | Реализованы Wayland-сценарии снимка экрана, выделения области, OCR и записи. Загрузчики, облачные назначения и автоматическая отправка не переносятся. |
| AmneziaVPN | Есть в активном профиле | Пакет установлен декларативно; профиль и учетные данные импортируются вручную. |
| GlazeWM | Заменен на Sway | Основной оконный менеджер, восемь рабочих столов, раскладки, floating rules и переключение окон реализованы. Привязки приложений к рабочим столам отложены; мониторы и координаты требуют физической проверки. |
| Google Chrome | Есть в активном профиле | Установлен, выбран браузером по умолчанию. Windows-профиль, сессии и расширения не копируются. |
| Windhawk | Частично заменен | Полезные действия распределены между Sway, keyd, Waybar и Yazi. Полная сверка всех 16 сохраненных модов еще не завершена. Резервная копия не содержит надежного признака активности каждого мода. |
| 7-Zip | Частично | Yazi использует RAR-совместимый 7-Zip и ouch для архивов. Отдельный файловый менеджер архивов намеренно не добавляется. GUI 7-Zip не переносится. |
| PowerToys | Частично | Vicinae заменяет PowerToys Run; Yazi покрывает часть File Explorer helpers; Waybar содержит управление яркостью. Остальные включенные функции перечислены ниже. |
| Python | Есть в активном профиле | Python 3 включен в инструментарий; uv используется для управления Python-проектами. |
| Node.js LTS | Есть в активном профиле | Используется Node.js 24, если он доступен в закрепленном Nixpkgs; предусмотрен пакетный fallback. |
| uv | Есть в активном профиле | Включен в профиль разработки. |
| JDK | Есть в активном профиле | Используется JDK 25; подключены Maven, Gradle и JDT Language Server. |
| Codex CLI | Есть в активном профиле | Установлен; Ctrl+Alt+Shift+C открывает отдельное Kitty OS window в текущем каталоге. Положение окна и запуск на реальном Sway-сеансе не проверены. |
| MSYS2 | Заменен | Используется нативный Nix toolchain: GCC, Clang, GDB, CMake, Ninja и Make. MSYS2 как среда не требуется. Полноценные шаблоны проектов еще не завершены. |
| Parabolic | Есть только в неактивном модуле | Пакет указан в home/media.nix, но этот модуль не импортируется. |
| Windows Terminal | Заменен на Kitty | Kitty включен в активный профиль; перенесены One Dark, FiraCode Nerd Font Mono, вкладки, панели, scrollback и часть сочетаний клавиш. |
| PowerShell 7 | Нет в активном профиле | Целевая оболочка — Zsh. PowerShell-профили Windows не запускаются в NixOS. |
| Oh My Posh | Есть в активном профиле | Включены темы, обертка длинного пути и двухстрочный prompt. Требуется интерактивная проверка. |
| eza | Есть в активном профиле | Включен; используется в alias ll. |
| bat | Есть в активном профиле | Включен. |
| fzf | Есть в активном профиле | Включен с Zsh integration. |
| zoxide | Есть в активном профиле | Включен с Zsh integration. |
| delta | Есть в активном профиле | Подключен к Git. |
| TimeTools.exe | Частично заменен | В Waybar есть timer и stopwatch. Требуется сверить точное поведение, настройки времени, уведомления и историю с сохраненным Windhawk-модом. |
| Hotkeys.exe | Не установлено соответствие | Бинарный инструмент есть в Windows-профиле, но его исходный код/полное назначение не установлены. Нельзя считать, что он полностью заменен настройками Sway/keyd. |
| FogramGuard.exe | Нет / неизвестно | Назначение и ожидаемое поведение не подтверждены. Эквивалент не настроен. |

## 4. Рабочий стол, оболочка и системные функции

| Windows-компонент | Целевое решение | Покрытие |
|---|---|---|
| GlazeWM / оконные сочетания | Sway | Основная механика перенесена: восемь рабочих столов, нулевые gaps, управление окнами, правила floating, Alt+F4 и Alt+Tab на монитор под указателем. Автоматическое распределение приложений по рабочим столам отложено. |
| Windows Terminal | Kitty | Настроены шрифт, цвета, вкладки, панели, scrollback, курсор, clipboard-поведение и отдельное окно Codex. Остались runtime-проверки и некоторые нюансы DnD/clipboard. |
| Explorer | Yazi | Yazi — единственный файловый менеджер. Настроены bookmarks plugin, архивы, preview, размеры каталогов и Git-статус. Сами Windows Quick Access/Pinned Folders не перенесены: список yamb bookmarks пуст. |
| Explorer Recycle Bin | Требует проверки | По конфигурации нельзя подтвердить эквивалентность полного цикла удаления/восстановления через FreeDesktop Trash. |
| Explorer pinned folders | Нет | В Windows сохранено 17 путей, включая Downloads, Projects, Studies, Media и WSL-папки. Они не преобразованы в Yazi bookmarks. Часть путей Windows не имеет прямого Linux-соответствия. |
| PowerToys Run | Vicinae | Замена включена; Super+Space. |
| PowerToys File Explorer helpers | Yazi | Частичное покрытие средствами Yazi: preview, Git, архивы и размеры. Нельзя считать, что воспроизведены все расширения Explorer. |
| Twinkle Tray / PowerDisplay | Waybar brightness | Обнаружение sysfs backlight и DDC/CI и управление устройствами задекларированы. Физическое сопоставление мониторов, шаги яркости и hotplug требуют тестирования. |
| Taskbar / Polybar | Waybar | Включены CPU/RAM/GPU/Docker, телефон, Syncthing-виджет, таймер, секундомер, музыка, tray/overflow, запись, микрофон, камера, сеть, громкость, яркость, раскладка, часы, power profile и батарея. Некоторые источники данных пока отсутствуют или зависят от железа. |
| Taskbar Volume Control | Waybar | Регулировка громкости колесом перенесена; middle-click mute для основного аудиовыхода не найден в активной конфигурации. |
| Taskbar media player | Waybar/MPRIS + rmpc | Есть play/pause, stop, переход к rmpc и регулировка громкости. Поведение исходного мини-плеера, прокрутка треков колесом и переключение сессий не повторены один к одному. |
| TimeTools / таймер | Waybar | Таймер и секундомер реализованы, но полная сверка настроек и истории еще нужна. Ctrl+Alt+H намеренно не переносится. |
| Windows theme | Stylix + Atom One Dark | Цветовая палитра централизована, шрифты FiraCode/Noto и Papirus Dark заданы. Windows-тема не копируется буквально. |
| Windows wallpaper | workstation-wallpaper | Реализованы выбор изображения/сплошного цвета и сохранение выбора. Резервная Wallpaper.png не подключена как начальная обоина; стартовый фон — One Dark. |
| Windows cursor | Simp1e One Dark | Декларативная производная тема курсора создана. Сборка и визуальная проверка еще нужны. |
| ShareX screenshots | Sway + grim/slurp + Satty | Есть снимок экрана, окна, области, сохранение, clipboard, OCR и аннотация. |
| ShareX region recording | wf-recorder | Есть запись выбранной области или главного монитора, пауза/возобновление и объединение сегментов. GIF-запись и облачные uploader-ы не перенесены. |
| AutoHotkey / Hotkeys | keyd + Sway + приложения | Часть конкретных сочетаний и удерживаемой прокрутки перенесена. Отдельная совместимая среда для запуска AHK-скриптов отсутствует; неизвестные сценарии Hotkeys.exe не покрыты. |

### 4.1. PowerToys: все включенные в Windows возможности

Согласно экспортированным настройкам, включены десять модулей PowerToys. Остальные функции, включая FancyZones, Workspaces и Keyboard Manager, в исходной конфигурации отключены и не должны считаться потерянными.

| Модуль Windows | NixOS | Результат |
|---|---|---|
| PowerToys Run | Vicinae | Перенесено |
| File Explorer helpers | Yazi | Частично |
| PowerDisplay | Waybar brightness | Реализовано в конфигурации; аппаратная приемка нужна |
| Image Resizer | ImageMagick | Есть CLI-зависимость для изображений, но GUI пакетный ресайзер не реализован |
| Always on Top | — | Не перенесено |
| Color Picker | — | Не перенесено |
| File Locksmith | — | Не перенесено |
| Find My Mouse | — | Не перенесено |
| Measure Tool | — | Не перенесено |
| PowerRename | — | Не перенесено |

Таким образом, PowerToys не перенесен целиком. Некоторые его функции намеренно не добавлялись в минимальную начальную систему.

### 4.2. Windhawk: подтвержденные решения

В резервной копии находятся 16 записей модов, но она не доказывает, какие из них были включены в момент создания снимка. Поэтому это сверка сохраненных настроек, а не точный список работавших модов.

| Поведение из Windows | NixOS | Результат |
|---|---|---|
| Right Alt → Left Ctrl | keyd | Реализовано в конфигурации |
| Fn-like Menu/Help navigation | keyd layer | Реализовано в конфигурации |
| Win+A / Win+Z удерживаемая прокрутка | Super+A / Super+Z | Реализовано |
| XButton1 / XButton2 удерживаемая прокрутка | uinput/Sway | Реализовано |
| Win+Alt+A переключение скорости прокрутки | Super+Alt+A | Реализовано |
| Alt+Tab по монитору указателя | Sway + wl-find-cursor | Код есть; нужна проверка глобальных координат на физическом Sway |
| Win+Alt+C копирование путей Explorer | Yazi Ctrl+Shift+C | Заменено внутри Yazi |
| Ctrl+Alt+T запуск Windows Terminal | Kitty | Заменено |
| Taskbar volume wheel | Waybar | Прокрутка громкости есть |
| Taskbar middle-click mute | Waybar | Для основного выхода не обнаружено |
| Taskbar Fluent Media Player | MPRIS/Waybar/rmpc | Частично |
| TimeTools | Waybar timer/stopwatch | Частично, нужна сверка поведения |
| F1 Blocker | — | Намеренно исключен |
| Win+Alt+Tab | — | Намеренно исключен |
| Изменение поведения Caps Lock, блокировка Win/Alt, старые Alt+Q/Alt+W | — | Намеренно исключено согласно утвержденным решениям |

## 5. Разработка и командная строка

| Windows / WSL | NixOS | Покрытие |
|---|---|---|
| GCC / G++ | gcc | Есть в активном профиле |
| Clang / clangd | clang, clang-tools | Есть; отдельный WSL clangd config с жесткой диагностикой в активном дереве NixOS не обнаружен |
| GDB | gdb | Есть |
| CMake / Ninja / Make | cmake, ninja, gnumake | Есть |
| MSYS2 UCRT64 | Nix toolchain | Заменено нативными пакетами |
| JDK 25 | jdk25 | Есть |
| Maven / Gradle / JDTLS | Maven, Gradle, jdt-language-server | Есть; проектные сценарии еще не приняты |
| Python / uv | python3, uv | Есть |
| Node.js | Node.js 24 | Есть |
| Codex CLI | codex | Есть; runtime-проверка отдельного окна ожидается |
| Docker Desktop | Rootless Docker Engine | Заменен. Задан BuildKit GC 20 GB и experimental=false; Compose/сборки/сеть еще нужно проверить |
| Git / Delta | Git + Delta | Базовая интеграция есть; переключение профилей личности/SSH отсутствует |
| VS Code C/C++ templates | GCC/Clang/CMake/Ninja/GDB toolchain | Компиляторы есть, но завершенных шаблонов C17/C++17/Make/CMake и проверки свежих проектов нет |
| PowerShell 7 | Zsh | PowerShell не включен в целевой профиль; это сознательная смена основной оболочки |
| WSL Ubuntu | Нативный NixOS | WSL не нужен в целевой системе. Команды и библиотеки Linux должны предоставляться Nix-профилем или devShell проекта |
| eza / bat / fzf / zoxide / delta | Те же утилиты | Есть |
| PowerShell backup / backup_size | Zsh backup / backup_size | Основные архивные команды перенесены в Zsh и Python |
| PowerShell storage: gpush/gremove/glist/gclear/gstorage | — | Не перенесено |
| PowerShell inline predictions / PSReadLine | Zsh completion, autosuggestions, syntax highlighting | Частично: другой shell и другой движок подсказок |
| Git config quotePath=false и пользовательские aliases | programs.git | Базовый Git есть, но quotePath=false и полный перенос aliases не подтверждены; identity/SSH остаются ручными |

### 5.1. Разница с полным WSL APT списком

Не каждый пакет Ubuntu нужно устанавливать в NixOS: часть является базовой утилитой, частью владеет сама система, часть нужна только конкретным проектам. Но среди явно перечисленных ручных пакетов WSL есть инструменты/библиотеки, для которых эквивалент в активном профиле пока не обнаружен:

- Valgrind и strace.
- pipx.
- TeX Live: texlive-lang-cyrillic, texlive-latex-base, texlive-latex-extra.
- ZeroMQ dev libraries: libzmq3-dev и cppzmq-dev.
- libgtest-dev — в Nix есть gtest, это функциональная замена, а не копия APT-пакета.

Их отсутствие не обязательно является проблемой. Нужно добавлять их только при сохранении соответствующих задач или проектов.

## 6. Браузеры, коммуникация и интеграции

| Windows | NixOS | Покрытие |
|---|---|---|
| Chrome | Google Chrome | Есть; выбран браузером по умолчанию. Профиль и расширения вручную |
| Firefox | Firefox | Есть; перенесены шесть безопасных UI preferences. Контейнеры, cookies, session, extension IDs и toolbar state не импортируются |
| Telegram Desktop | Telegram Desktop | Пакет и tg URL handler есть; вход, автозапуск и transfer проверяются вручную |
| AmneziaVPN | AmneziaVPN | Есть; конфигурация подключения и credentials вручную |
| Crow Translate | Crow Translate + Tesseract | Пакет, английский/русский OCR и seed настроек есть. Глобальные Sway D-Bus сочетания еще не подключены; голосовые модели требуют настройки. П pinned Nixpkgs package — 4.0.2; совместимость selected text на Wayland требует проверки |
| Phone Link | KDE Connect | Замена настроена; ручное сопряжение и разрешения firewall остаются |
| Google Drive desktop | — | Не перенесено; в активном профиле нет клиента/монтирования Google Drive |
| Happ | — | Эквивалент не определен: по имеющимся данным нельзя надежно установить, какую именно функцию Happ нужно воспроизвести |
| Microsoft Edge | Chrome / Firefox | Edge не включен; отдельный профиль Edge не переносится |
| ChatGPT Desktop | VS Code ChatGPT extension + Codex CLI | Частичное перекрытие. Нативное desktop-приложение ChatGPT в активном профиле отсутствует |
| Bitwarden | Browser extensions | Установка расширения вручную; desktop-приложение намеренно исключено |
| Syncthing phone pairing | KDE Connect | Сервисы есть; pairing и передача файлов пока не приняты на реальном устройстве |

**Важное ограничение KDE Connect:** NixOS firewall включен, но TCP/UDP диапазон KDE Connect 1714–1764 пока не открыт. Перед добавлением исключения надо ограничить его доверенным LAN-интерфейсом.

## 7. Документы, мультимедиа и хранение данных

Это наиболее существенная часть аудита: часть кода уже существует, но соответствующие Home Manager-модули не подключены к активному workstation.

| Windows приложение / сценарий | Что найдено в NixOS | Фактический статус |
|---|---|---|
| SumatraPDF | Okular + seed настроек | Перенесены инверсия цветов страниц, Fit Page, вкладки и позиция чтения документа. Нет точного аналога предотвращения сна в полноэкранном режиме и полного восстановления сессии |
| Obsidian | Obsidian + глобальный seed | Активен. Перенесен en-US spellcheck; vault path и восемь community plugins не восстановлены полноценно |
| LibreOffice | LibreOffice | Активен; пользовательские документы/шаблоны и совместимость еще не проверялись |
| Qalculate | GUI и CLI Qalculate | Активен |
| MusicBee | MPD/rmpc в home/media.nix | **Не активировано.** Конфигурация playback есть в неимпортируемом модуле; Waybar MPRIS сам по себе не заменяет работающий MPD |
| VLC | mpv | **Частично.** mpv указан среди Yazi runtime dependencies, но media-модуль и общие MIME defaults не активны |
| OBS Studio | OBS seeds и programs.obs-studio в home/media.nix | **Не активировано.** Профили 16:10/16:9 и сцены сохранены в репозитории, но модуль не импортируется |
| GIMP | GIMP seeds в home/media.nix | **Не активировано.** Перенесены некоторые настройки и zoom shortcuts, но модуль не входит в активный профиль |
| Shotcut | Пакет в home/media.nix | **Не активировано.** Windows settings export отсутствует, настройки требуют ручной реконструкции |
| Parabolic / yt-dlp | Пакеты в home/media.nix | **Не активировано.** Профиль Parabolic не переносится из opaque app.db |
| HandBrake | В home/media.nix | Не входит в активный профиль и явно исключен решением пользователя. Но запись пакета все еще осталась в неактивном legacy-модуле |
| Syncplay | — | Не перенесено; VLC Syncplay Lua integration исключена |
| Syncthing | home/storage.nix + Waybar widget | **Не активировано.** Модуль с сервисом не импортируется. Три Windows folder policies изучены, но Linux folder paths и новые device/folder IDs не настроены |
| VeraCrypt | home/storage.nix | **Не активировано.** Настройки безопасности изучены частично, но пакет отсутствует в активном профиле |
| qBittorrent | home/storage.nix | **Не активировано.** В исходных настройках нет категорий/RSS/watched folders с данными для переноса; clean profile еще не создан |
| FreeFileSync | — | Исключен в пользу Syncthing, который пока также не активирован |
| Google Drive | — | Нет клиента и мигрированного сценария |
| 7-Zip archives | Yazi + _7zz-rar + ouch | Архивный workflow в Yazi есть в активной конфигурации; runtime acceptance еще нужна |

### 7.1. Конфликты неактивных модулей

Перед включением медиа- и storage-настроек необходимо отдельно разобрать legacy-файлы:

- home/media.nix содержит HandBrake, Flameshot и maim. HandBrake явно отклонен, а Flameshot/maim — устаревшая X11-цепочка захвата. Импортировать этот модуль целиком нельзя.
- home/storage.nix подключает Xarchiver и назначает его обработчиком архивов. Это противоречит утвержденному требованию Yazi как единственного файлового/архивного UI.
- Waybar уже содержит Syncthing status widget, но сам Syncthing service находится в неактивном home/storage.nix. Виджет не означает, что синхронизация включена.

## 8. Все 28 каталогов Apps: итоговое решение

| Каталог Windows backup | Итог |
|---|---|
| DBeaver | Не включен; сознательно вне базового набора |
| DaVinci Resolve | Исключен; выбран Shotcut, но его модуль пока неактивен |
| Docker Desktop | Заменен на rootless Docker Engine; базовая конфигурация активна |
| Firefox | Активен; перенесены только выбранные безопасные preferences |
| FreeFileSync | Исключен в пользу Syncthing; Syncthing пока неактивен |
| GIMP | Часть preferences подготовлена; модуль неактивен |
| Git | Активен; профили identities/SSH и полный перенос пользовательских настроек не завершены |
| GlazeWM | Заменен на Sway; часть правил и desktop behaviors отложена |
| HandBrake | Явно исключен; остаточная ссылка в неактивном media module требует очистки |
| IntelliJ IDEA | Явно исключен; VS Code — единственный GUI editor |
| MusicBee | Заменен проектом MPD/rmpc, но тот пока неактивен |
| OBS Studio | Seed профилей/сцен подготовлен; модуль неактивен |
| Obsidian | Активен; глобальные настройки перенесены частично |
| Parabolic | Подготовлен пакет в неактивном media module; opaque database не переносится |
| Phone Link | Заменен на KDE Connect; pairing/firewall/runtime требуют завершения |
| PowerToys | Только выборочная замена; шесть из десяти включенных функций не имеют отдельного аналога |
| ShareX | Заменен локальными Wayland capture/recording workflows; uploaders исключены |
| Snipping Tool | Настройки бинарные и непереносимые; сценарии снимков закрывает ShareX replacement |
| Steam | Не входит в утвержденный базовый набор |
| SumatraPDF | Заменен на Okular; важные reading preferences перенесены |
| Syncthing | Настройки folder policy изучены, модуль неактивен |
| Twinkle Tray | Заменен на Waybar brightness; реальные мониторы еще не проверены |
| VLC | Заменен на mpv по замыслу, но media module неактивен; пока только Yazi runtime dependency |
| VSCode | Активен, миграция частичная |
| VeraCrypt | Модуль есть, но неактивен |
| Windows Terminal | Заменен на Kitty |
| clangd | Пакет clang-tools есть; перенос отдельного строгого config.yaml не подтвержден |
| qBittorrent | Модуль есть, но неактивен |

## 9. Дополнительные программы из Packages-Lock.json

Packages-Lock содержит больше программ, чем профиль MainPC, а также runtime-зависимости Windows. Само наличие записи в lock-файле не означает, что пользователь ожидает эту программу в NixOS.

| Запись / класс | Решение |
|---|---|
| AutoHotkey | Не установлен. Часть пользовательских действий перенесена в keyd/Sway; общая совместимость AHK-скриптов отсутствует |
| Google Drive | Не перенесен |
| Happ | Нет подтвержденной замены; назначение нужно уточнить при отдельной работе с ним |
| Microsoft Edge | Не перенесен; Chrome/Firefox выбраны |
| OpenAI ChatGPT Store app | Desktop app отсутствует; часть работы доступна через VS Code extension/Codex CLI |
| WinDbg, Windows ADK, WinPE Addon | Windows-specific tooling; Linux-эквивалент для отладки — GDB, для создания WinPE прямого аналога нет и он не включен |
| .NET Desktop Runtime, VC++ Redistributables, Windows App Runtime, UI.Xaml | Компоненты Windows-зависимостей, не самостоятельные приложения Linux-профиля |
| Syncplay | Не перенесен |
| Steam | Не включен в утвержденный базовый набор |
| MS Store ID XP89DCGQ3K6VLD | Идентификатор в lock-файле не сопоставлен с названием приложения |

## 10. Приоритетные незакрытые разрывы

По результатам сверки, самые заметные пропуски, если критерием является покрытие реально используемых Windows-сценариев:

1. **Хранение и синхронизация:** включить Syncthing после проектирования путей, настроить три folder policies, вручную создать новые device/folder IDs и проверить на тестовых данных.
2. **Мультимедиа:** очистить home/media.nix от отвергнутых/устаревших компонентов и решить, какие из MPD/rmpc, OBS, GIMP, Shotcut, Parabolic/yt-dlp нужно реально активировать.
3. **Google Drive:** отдельного клиента или mount-интеграции нет.
4. **PowerToys:** Always on Top, Color Picker, File Locksmith, Find My Mouse, Measure Tool и PowerRename отсутствуют; Image Resizer доступен только как потенциальный ImageMagick CLI workflow.
5. **Explorer favorites:** 17 закрепленных путей не перенесены в yamb bookmarks.
6. **Git:** отсутствует менеджер Git/SSH профилей; quotePath=false и полный набор portable aliases не подтверждены.
7. **VS Code:** 33 расширения уже настроены, однако полный перенос настроек и клавиш не завершен; задачи и отладка нуждаются в проверке.
8. **Crow Translate:** глобальные действия Sway через D-Bus еще не подключены, а selected text / screen-region workflows требуют проверки совместимости с Sway.
9. **Личные программы:** Hotkeys.exe и FogramGuard.exe не имеют подтвержденного аналога; TimeTools перенесен не полностью.
10. **Приложения и устройства:** KDE Connect pairing/firewall, реальная яркость мониторов, камера, аудио и физические EDID еще не приняты.

## 11. Что сознательно не следует переносить

Это не пробелы миграции, а утвержденные исключения или неподходящее для переноса состояние:

- IntelliJ IDEA, DBeaver, DaVinci Resolve, FreeFileSync, HandBrake и Steam — не входят в выбранный базовый набор.
- Thunar, Dolphin, Xarchiver, Double Commander и другие файловые менеджеры — запрещены требованием оставить только Yazi.
- Сессии Windows-приложений, cookies, идентификаторы профилей браузеров, VPN credentials, OBS stream keys, Syncthing IDs, account tokens, application caches и Windows-specific paths — не копируются в Nix store или Git.
- Windows monitor IDs, display geometry, device IDs and hardware-specific encoder choices — нужно определить на реальной машине.
- Отключенные Windows PowerToys/Windhawk features и отвергнутые shortcut remappings не нужно возвращать в проект только ради формального совпадения.

## 12. Ограничения достоверности

- BackupManifest говорит о наличии файлов в резервной копии, а не о том, что каждый экспорт свежий или успешно восстанавливается.
- Packages-Lock смешивает выбранные пользователем программы, зависимости и компоненты Windows.
- Windhawk snapshot подтверждает сохраненные настройки 16 модов, но не состояние их включения.
- Конфигурация NixOS пока не собиралась и не проверялась целиком в этой сессии; декларативное наличие пакета или службы не подтверждает успешный запуск.
- В проекте есть только nixosConfigurations.audit с намеренно неверным root-device placeholder. Это evaluation-only конфигурация, ее нельзя загружать или активировать. Физический nixosConfigurations.workstation еще не создан.
- Никакие физические устройства и сценарии Sway/Wayland не проверялись в рамках этого аудита.

**Итог:** ядро рабочего окружения уже спроектировано, но NixOS пока нельзя считать полным функциональным эквивалентом Windows. Главный источник ложного ощущения готовности — неактивные home/media.nix и home/storage.nix: их наличие в Git не означает, что соответствующие приложения и службы попадут в систему.
