# Audiogram Studio

Десктопний застосунок для Windows і macOS, який робить з аудіо подкасту відео для YouTube: обкладинка, текст і анімована звукова хвиля.

Застосунок у розробці: його можна запустити з вихідного коду, готових збірок ще немає.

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

## Як зробити відео

1. На вкладці «Файли» оберіть аудіо й обкладинку, на вкладці «Текст» введіть назву.
2. Перевірте кадр у перегляді праворуч. Хвиля там лише приклад.
3. Натисніть «Тестовий рендер 15 с», щоб побачити справжню хвилю.
4. Натисніть «Створити відео».

Щоб для наступного випуску не налаштовувати все знову, збережіть пресет стилю в меню «Файл». Останні налаштування застосунок пам'ятає сам.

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
