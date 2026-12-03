# ASCII Eye — живые обои для Linux Mint (Cinnamon / X11)

<p align="center">
  <a href="screenshots/desktop.jpg"><img src="screenshots/desktop.jpg" alt="ASCII Eye — багровый глаз на рабочем столе" width="880"></a>
</p>

Багровый «ксерокс»-глаз из мелких глифов: смотрит за курсором, моргает,
дышит, пульсирует и ломается breaker-глитчами. Окно кликается насквозь,
лежит под окнами и на всех рабочих столах — как настоящие обои.

Работает на **Cinnamon/X11**. На Wayland не рассчитан (см. «Если что-то не так»).

## Возможности

- Один большой глаз по центру, собранный из глифов (3 тона: чёрный / багровый / белый).
- Следит за курсором с инерцией, моргает, зрачок дышит и пульсирует.
- Вокруг — «кожа» с трещинами, красной крупой, пылью и угольками.
- Breaker-глитчи: разрывы строк, datamosh-блоки, сканлайны, RGB-сдвиг; клик — overdrive.
- Клики проходят насквозь, окно не в панели задач, на всех рабочих столах.
- Низкий CPU: рендер ~1 млн пикселей, 24 fps, авто-троттлинг до 15 fps при простое.

## Установка

Три шага, всё в терминале. Открыть терминал: **Ctrl+Alt+T**.

### Шаг 1. Зависимости (один раз)

Скопируй блок целиком, вставь в терминал и нажми Enter. Пароль — от твоего
аккаунта Mint (при вводе символы не видны — это нормально).

```bash
sudo apt update
sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
                    python3-cairo python3-numpy python3-pil python3-tomli
```

### Шаг 2. Скачать

```bash
git clone https://github.com/erian0318/ascii-eye-mint.git
cd ascii-eye-mint
```

Нет `git`? Поставь: `sudo apt install -y git`. Или нажми **Code → Download ZIP**,
распакуй и зайди в папку — например `cd ~/Загрузки/ascii-eye-mint-main`
(в английской локали `~/Downloads/ascii-eye-mint-main`).

### Шаг 3. Установить и запустить

```bash
chmod +x *.sh
./install.sh
```

Скрипт скопирует приложение в `~/.local/share/ascii-eye`, включит автозапуск
при входе и сразу запустит обои.

### Всё одной командой

Если не хочется по шагам — вставь это целиком:

```bash
sudo apt update && sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
  python3-cairo python3-numpy python3-pil python3-tomli && \
git clone https://github.com/erian0318/ascii-eye-mint.git && \
cd ascii-eye-mint && chmod +x *.sh && ./install.sh
```

### Проверить и остановить

```bash
python3 ~/.local/share/ascii-eye/main.py --status   # работает?
~/.local/share/ascii-eye/stop.sh                    # убрать глаз
~/.local/share/ascii-eye/start.sh                   # вернуть
```

Если после `install.sh` глаз не появился — смотри лог `~/.cache/ascii-eye.log`.

> Python — системный `python3` (не venv), как в Linux Mint по умолчанию.

## Обновление

Если обои уже установлены, обновиться до свежей версии:

```bash
cd ~/ascii-eye-mint
git pull
./install.sh
```

`install.sh` сам остановит старый экземпляр, скопирует новые файлы и запустит
обои заново. Конфиг сохраняется: если ты его правил, новая версия ляжет рядом
как `config.toml.new` — старые настройки не потеряются.

Всё одной строкой:

```bash
cd ~/ascii-eye-mint && git pull && ./install.sh
```

Если папку с репозиторием удалял — просто поставь заново по инструкции выше.

## Полное удаление и переустановка

Если что-то сломалось и хочется начать с чистого листа — сначала удали всё:

```bash
~/.local/share/ascii-eye/uninstall.sh
rm -rf ~/.local/share/ascii-eye
rm -f ~/.config/autostart/ascii-eye.desktop
rm -f ~/.local/share/applications/ascii-eye.desktop
rm -f ~/.cache/ascii-eye.log
rm -rf ~/ascii-eye-mint
```

Затем поставь заново:

```bash
cd ~
git clone https://github.com/erian0318/ascii-eye-mint.git
cd ascii-eye-mint
chmod +x *.sh
./install.sh
```

Одной строкой (удаление + чистая установка):

```bash
~/.local/share/ascii-eye/uninstall.sh 2>/dev/null; rm -rf ~/.local/share/ascii-eye ~/ascii-eye-mint; rm -f ~/.config/autostart/ascii-eye.desktop ~/.local/share/applications/ascii-eye.desktop ~/.cache/ascii-eye.log; cd ~ && git clone https://github.com/erian0318/ascii-eye-mint.git && cd ascii-eye-mint && chmod +x *.sh && ./install.sh
```

`uninstall.sh` сохраняет копию конфига в `~/.config/ascii-eye.toml.bak` —
если она не нужна, удали и её.

## Управление

```bash
~/.local/share/ascii-eye/start.sh    # запустить в фоне
~/.local/share/ascii-eye/stop.sh     # остановить
~/.local/share/ascii-eye/toggle.sh   # вкл/выкл
~/.local/share/ascii-eye/run.sh      # запуск в терминале (для отладки)
```

Проверить, работает ли: `python3 ~/.local/share/ascii-eye/main.py --status`.
Лог: `~/.cache/ascii-eye.log`.

Автозапуск включается установщиком (`~/.config/autostart/ascii-eye.desktop`).
Убрать автозапуск — удалить этот файл. Полностью удалить всё — `uninstall.sh`
(копия конфига сохранится в `~/.config/ascii-eye.toml.bak`).

## Настройка

Всё в одном файле: `~/.local/share/ascii-eye/config.toml`.
После правок:

```bash
~/.local/share/ascii-eye/stop.sh && ~/.local/share/ascii-eye/start.sh
```

Что чаще всего крутят:

| Параметр | Что делает |
|---|---|
| `display.fps` | кадры/с (24 по умолчанию; 20 — легче, 30 — плавнее) |
| `display.brightness` | яркость глаза |
| `display.canvas_pixels` | бюджет пикселей канвы: меньше = быстрее, больше = чётче |
| `display.max_upscale` | максимальное растяжение канвы (крупнее глаз) |
| `presets.crimson_ink.size_frac` | ширина глаза от ширины канвы (0.7–0.9) |
| `presets.crimson_ink.glitch` | сила/частота глитчей (0…1) |
| `presets.crimson_ink.follow_stiffness` | резкость слежения за курсором |
| `palette.*` | цвета: белок, радужка, кожа, трещины, блик |

Палитра — 3 тона: чёрный фон, багровая радужка/кожа, белый белок.
Меняешь `sclera`, `iris_outer`, `iris_inner` — меняется «настроение» глаза.

`style = "ink"` — единственный стиль в этой сборке (багровый ксерокс).

**2K/4K.** Канва по умолчанию ~1 млн пикселей и растягивается до экрана.
На 2560×1440/3840×2160 глаз будет крупным, но мягче. Если хочется резче:
`canvas_pixels = 1600000` (2K) или `2200000` (4K) и `max_upscale = 2.0`,
но тогда вырастет нагрузка на CPU — проверяй `fps` и температуру.

## Скриншоты

| Взгляд в сторону | Глитч / overdrive |
|---|---|
| ![](screenshots/look.jpg) | ![](screenshots/glitch.jpg) |

## Как это устроено

- `renderer_ink.py` считает глаз на numpy-канве из ячеек-глифов (~1 млн px):
  склера, радужка с радиальными волокнами, зрачок, веки, кожа и трещины.
  Статичные слои (кожа, трещины, вены, виньетка) считаются один раз.
- Готовый RGBA-буфер отдаётся в cairo `ImageSurface` без копирования;
  GTK рисует его на весь экран с аккуратным растяжением.
- Глитчи — пост-обработка буфера: сдвиги полос, datamosh-блоки, сканлайны,
  RGB-расслоение. Никакого видео и GPU не нужно.

## Если что-то не так

**Глаз не виден, вместо него обычный рабочий стол**
- Смотри лог: `tail -n 30 ~/.cache/ascii-eye.log`. Свежая версия пишет туда
  две контрольные строки:
  - `ASCII Eye: окно 0x… 1280x720 …` — окно создано и растянуто на экран;
  - `ASCII Eye: первый кадр отрисован` — рендер дошёл до экрана.
- Нет строки про окно → приложение не дошло до показа (ошибка выше в логе).
- Есть «окно», нет «первый кадр» → падает отрисовка, в логе будет traceback.
- Есть обе строки → окно рисует, но его перекрывают. Поставь в конфиге
  `desktop_icons = "hidden"`, перезапусти: `stop.sh && start.sh`.
- Проверь сессию: `echo $XDG_SESSION_TYPE` → должно быть `x11`.
- Убедись, что стоит свежая версия: `cd ~/ascii-eye-mint && git pull && ./install.sh`
  (старый процесс держит в памяти старый код, установщик его перезапускает).

**Иконки рабочего стола**
- По умолчанию `desktop_icons = "hidden"`: глаз лежит поверх иконок, поэтому
  сами иконки за ним не видны. Это самый надёжный режим — ни обои
  (`csd-background`), ни `nemo-desktop` не могут спрятать глаз.
- Нужны иконки поверх глаза? Поставь `desktop_icons = "above"` и перезапусти.
  Тогда один раз пересоздаётся окно Nemo и иконки поднимаются наверх. На части
  систем Nemo рисует и сам фон — тогда глаз уйдёт под него, верни `"hidden"`.
- На Cinnamon обои рисует `csd-background`, иконки — `nemo-desktop`, порядок
  задаёт `Muffin`. Поэтому окно нельзя «опускать вниз»: оно окажется под
  обоями. Если правишь код, не добавляй `win.lower()`.
- Ещё вариант — `window_type = "normal"` в конфиге: обычное окно поверх обоев,
  ниже всех приложений. Помогает, если слой `desktop` ведёт себя странно.

**Тормозит / греется**
- Уменьши `display.canvas_pixels` до `700000`–`800000`.
- Поставь `display.fps = 20` и `max_upscale = 1.2`.
- `scale_filter = "nearest"` чуть дешевле и даёт «жёсткие» пиксели.

**Wayland**
- Нужна X11-сессия. На экране входа Cinnamon выбери «Cinnamon (X11)».

**Хочу вернуть свои обои**
- `stop.sh` — глаз исчезнет, останется обычный рабочий стол.
- `uninstall.sh` — убрать автозапуск и файлы.

## Состав

```
main.py            GTK3-окно на весь экран, клик-сквозь, PID, fps
renderer_ink.py    рендер багрового ASCII-глаза в RGBA (numpy)
eye_model.py       взгляд/моргание/зрачок/глитчи/пульс
glyphs.py          атлас глифов из шрифта (Pillow)
pointer.py         курсор/клики через X11 root window
x11desk.py         опционально: поднять иконки nemo-desktop над сценой (libX11)
config.py          чтение config.toml (tomllib/tomli)
config.toml        все настройки
*.sh               запуск/остановка/установка
ascii-eye.desktop  шаблон автозапуска
```

## English

**ASCII Eye** is a live wallpaper for Linux Mint Cinnamon (X11): a crimson
"xerox ink" eye made of glyphs that follows the cursor, blinks, breathes and
glitches. The window is click-through, stays below normal windows on all
workspaces, and is started automatically at login.

**Install**

```bash
sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
                    python3-cairo python3-numpy python3-pil python3-tomli
git clone https://github.com/erian0318/ascii-eye-mint.git
cd ascii-eye-mint && chmod +x *.sh && ./install.sh
```

The installer copies the app to `~/.local/share/ascii-eye`, adds it to
autostart, and launches it right away. X11 only (Cinnamon/X11 session).
Requires the `DejaVu Sans Mono` font (preinstalled on Mint). Config:
`~/.local/share/ascii-eye/config.toml`.

**Update**

```bash
cd ascii-eye-mint && git pull && ./install.sh
```

The installer stops the running instance, copies the new files, and starts the
wallpaper again. Your config is kept (a possible new default lands next to it
as `config.toml.new`).

**Desktop icons.** By default the eye covers them (`desktop_icons = "hidden"`).
Set `desktop_icons = "above"` to raise Nemo's icons above the eye; on some
systems Nemo also paints the background, which hides the eye — go back to
`"hidden"`.
