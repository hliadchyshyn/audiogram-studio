# Audiogram Studio

Десктопний застосунок для Windows і macOS, який робить з аудіо подкасту відео для YouTube: обкладинка, текст і анімована звукова хвиля.

Застосунок у розробці: поки що готовий рендер кадру з командного рядка, відео й графічного інтерфейсу ще немає.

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

## Перевірки для розробки

```
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
