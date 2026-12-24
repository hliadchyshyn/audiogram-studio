# Changelog

## Unreleased

### Етап 1. Налаштування і верстка тексту

- `config.py`: модель усіх налаштувань, перевірка значень, збереження й завантаження JSON.
- `layout.py`: перенос по словах, ручні переноси, автозменшення шрифту, попередження про переповнення, центрування відносно обкладинки.

### Етап 0. Каркас

- `pyproject.toml`, `uv.lock`, ruff, pytest.
- Точка входу `python -m audiogram` з `--help` і `--version`.
- CI: ruff і pytest на Windows та macOS.
- Шрифти Inter 4.1 (Regular, Bold) з офіційного релізу `rsms/inter` разом з `OFL.txt`.
