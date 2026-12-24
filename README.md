# Audiogram Studio

Десктопний застосунок для Windows і macOS, який робить з аудіо подкасту відео для YouTube: обкладинка, текст і анімована звукова хвиля.

## Встановлення

Завантажте архів для своєї системи зі сторінки [Releases](https://github.com/hliadchyshyn/audiogram-studio/releases). Python і ffmpeg встановлювати не треба.

| Система | Архів |
|---|---|
| Windows 10/11 | `AudiogramStudio-windows-x64.zip` |
| macOS 14+, Apple Silicon (M1 і новіші) | `AudiogramStudio-macos-arm64.zip` |
| macOS 14+, Intel | `AudiogramStudio-macos-x64.zip` |

Застосунок не підписаний сертифікатом, тому система попередить про це під час першого запуску.

**Windows**

1. Розпакуйте архів повністю, не запускайте застосунок просто з архіву.
2. Відкрийте теку `AudiogramStudio` і запустіть `AudiogramStudio.exe`.
3. Якщо з'явиться вікно SmartScreen, натисніть «Докладніше» → «Виконати в будь-якому разі».

**macOS**

1. Розпакуйте архів і перетягніть `AudiogramStudio.app` у теку «Програми» (Applications).
2. macOS 14: клацніть застосунок правою кнопкою → «Відкрити» → «Відкрити».
3. macOS 15 і новіші: спробуйте запустити застосунок, закрийте попередження, відкрийте «Системні параметри» → «Приватність і безпека» і внизу натисніть «Усе одно відкрити».
4. Якщо це не допомогло, виконайте в Terminal і запустіть знову:

```
xattr -dr com.apple.quarantine /Applications/AudiogramStudio.app
```

## Як зробити відео

1. На вкладці «Файли» оберіть аудіо й обкладинку, на вкладці «Текст» введіть назву.
2. Перевірте кадр у перегляді праворуч. Хвиля там лише приклад.
3. Натисніть «Тестовий рендер 15 с», щоб побачити справжню хвилю. Якщо вона замала, збільште «Підсилення хвилі» на вкладці «Хвиля».
4. Натисніть «Створити відео».

Щоб для наступного випуску не налаштовувати все знову, збережіть пресет стилю в меню «Файл». Останні налаштування застосунок пам'ятає сам.

Мову інтерфейсу (українська або англійська) можна змінити в меню «Налаштування».

## Встановлення uv

**Windows** (PowerShell):

```
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS** (Terminal):

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Після встановлення відкрийте новий термінал. Python 3.12 `uv` завантажить сам.

## Запуск із вихідного коду

```
git clone https://github.com/hliadchyshyn/audiogram-studio.git
cd audiogram-studio
uv sync
uv run python -m audiogram
```

## Кадр із командного рядка

```
uv run python -m audiogram frame examples/demo.audiogram.json -o frame.png
```

## Відео з командного рядка

У файлі проєкту вкажіть `files.audio` і `files.cover`. Відносні шляхи рахуються від теки проєкту.

```
uv run python -m audiogram render project.json -o video.mp4
uv run python -m audiogram render project.json -o test.mp4 --start 60 --duration 15
uv run python -m audiogram print-cmd project.json
```

Без `-o` відео зберігається поруч з аудіо під назвою випуску. `print-cmd` показує команду ffmpeg для PowerShell (Windows) або Terminal (macOS); її результат зберігається у файл `*.part.mp4`.

Журнали й кадри всіх рендерів лежать у `%LOCALAPPDATA%\AudiogramStudio\renders` (Windows) або `~/Library/Logs/AudiogramStudio/renders` (macOS).

## Перевірки для розробки

```
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Збірка

```
uv sync --group build
uv run --no-sync pyinstaller --noconfirm packaging/audiogram.spec
```

Результат з'явиться в теці `dist`. Архіви для релізу збирає GitHub Actions: змініть версію в `pyproject.toml`, виконайте `uv lock` і запуште тег `v<версія>`.

## Ліцензії

Код застосунку поширюється під ліцензією [MIT](LICENSE). Ліцензії ffmpeg, Qt, Inter та інших компонентів описані в [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
