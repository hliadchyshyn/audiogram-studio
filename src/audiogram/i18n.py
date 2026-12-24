"""All user interface texts. Must not import Qt."""

import errno
from collections.abc import Iterable

from audiogram.config import ConfigWarning

UK = {
    "app.title": "Audiogram Studio",
    # Menu
    "menu.file": "Файл",
    "menu.open_project": "Відкрити проєкт…",
    "menu.save_project": "Зберегти проєкт…",
    "menu.open_preset": "Застосувати пресет стилю…",
    "menu.save_preset": "Зберегти пресет стилю…",
    "menu.quit": "Вийти",
    "menu.settings": "Налаштування",
    "menu.choose_ffmpeg": "Вказати свій ffmpeg…",
    "menu.bundled_ffmpeg": "Використовувати вбудований ffmpeg",
    # Tabs and groups
    "tab.files": "Файли",
    "tab.text": "Текст",
    "tab.background": "Фон",
    "tab.cover": "Обкладинка",
    "tab.wave": "Хвиля",
    "tab.video": "Відео",
    "group.podcast": "Назва подкасту",
    "group.episode": "Назва випуску",
    "group.hosts": "Ведучі / підпис",
    "group.column": "Розташування тексту",
    # Fields
    "field.files": "Файли",
    "field.files.audio": "Аудіо",
    "field.files.cover": "Обкладинка",
    "field.files.output": "Зберегти як",
    "field.text": "Текст",
    "field.text.podcast": "Назва подкасту",
    "field.text.episode": "Назва випуску",
    "field.text.hosts": "Ведучі",
    "field.text.x": "Позиція X",
    "field.text.width": "Ширина колонки",
    "field.text.offset_y": "Зсув по Y",
    "field.text.max_lines": "Максимум рядків назви",
    "field.text.min_size": "Мінімальний розмір шрифту",
    "field.text.line_spacing": "Міжрядковий інтервал",
    "field.text.gap_after_podcast": "Відступ після подкасту",
    "field.text.gap_after_episode": "Відступ після назви",
    "field.block.text": "Текст",
    "field.block.font": "Шрифт",
    "field.block.size": "Розмір",
    "field.block.bold": "Жирний",
    "field.block.color": "Колір",
    "field.block.opacity": "Непрозорість, %",
    "field.background": "Фон",
    "field.background.mode": "Режим",
    "field.background.blur_radius": "Радіус розмиття",
    "field.background.darken": "Затемнення, %",
    "field.background.color": "Колір",
    "field.background.image": "Картинка",
    "field.cover": "Обкладинка",
    "field.cover.fit": "Неквадратна обкладинка",
    "field.cover.size": "Розмір",
    "field.cover.x": "Позиція X",
    "field.cover.y": "Позиція Y",
    "field.cover.corner_radius": "Скруглення кутів",
    "field.cover.shadow": "Тінь",
    "field.wave": "Хвиля",
    "field.wave.mode": "Стиль",
    "field.wave.color": "Колір",
    "field.wave.opacity": "Непрозорість, %",
    "field.wave.width": "Ширина",
    "field.wave.height": "Висота",
    "field.wave.x": "Позиція X",
    "field.wave.y": "Позиція Y",
    "field.wave.mono": "Звести в моно",
    "field.video": "Відео",
    "field.video.resolution": "Роздільна здатність",
    "field.video.fps": "Кадрів за секунду",
    "field.video.preset": "Швидкість кодування (preset)",
    "field.video.crf": "Якість (CRF, менше = краще)",
    "field.video.audio_kbps": "Аудіо, kbps",
    "field.video.test_start": "Тестовий рендер з",
    # Choices
    "choice.blur": "Розмита обкладинка",
    "choice.color": "Суцільний колір",
    "choice.image": "Власна картинка",
    "choice.crop": "Обрізати",
    "choice.pad": "Вписати з полями",
    "choice.cline": "Симетричні лінії (cline)",
    "choice.line": "Лінії (line)",
    "choice.p2p": "Крива (p2p)",
    "choice.point": "Точки (point)",
    # Editors
    "editor.browse": "Обрати…",
    "editor.clear": "Очистити",
    "editor.bundled_font": "Inter (вбудований)",
    "editor.not_set": "не обрано",
    "filter.audio": "Аудіо (*.wav *.mp3 *.m4a *.flac)",
    "filter.image": "Зображення (*.jpg *.jpeg *.png)",
    "filter.font": "Шрифти (*.ttf *.otf)",
    "filter.video": "Відео MP4 (*.mp4)",
    "filter.png": "Зображення PNG (*.png)",
    "filter.project": "Проєкт (*.audiogram.json)",
    "filter.preset": "Пресет стилю (*.preset.json)",
    "filter.any": "Усі файли (*)",
    "audio.duration": "Тривалість: {duration}",
    # Preview and render
    "preview.sample": "приклад",
    "render.test": "Тестовий рендер 15 с",
    "render.save_frame": "Зберегти кадр як PNG",
    "render.create": "Створити відео",
    "render.cancel": "Скасувати",
    "render.open": "Відкрити відео",
    "render.show": "Показати в папці",
    "render.preparing": "Підготовка…",
    "render.progress": "{percent} % · минуло {elapsed} · лишилось ~{left}",
    "render.cancelling": "Скасування…",
    "render.done": "Готово за {elapsed}: {path}",
    "render.failed": "Відео не створено",
    "render.frame_saved": "Кадр збережено: {path}",
    "log.title": "Журнал",
    "log.copy": "Копіювати команду",
    # Questions
    "ask.overwrite": "Файл уже існує. Замінити його?\n{path}",
    "ask.quit": "Відео ще створюється. Скасувати рендер і вийти?",
    # Warnings
    "warning.unknown_field": "{field}: невідомий параметр, пропущено",
    "warning.invalid_type": "{field}: хибне значення, взято стандартне",
    "warning.out_of_range": "{field}: значення поза межами: {detail}",
    "warning.invalid_choice": "{field}: недопустиме значення: {detail}",
    "warning.invalid_color": "{field}: хибний колір: {detail}",
    "warning.out_of_frame": "{field}: виходить за межі кадру",
    "warning.font_unreadable": "{field}: файл не читається, використано Inter",
    "warning.text_overflow": "{field}: текст не влазить навіть найменшим шрифтом",
    "warning.image_not_set": "{field}: файл не обрано",
    "warning.image_unreadable": "{field}: зображення не читається",
    # Errors
    "error.invalid_json": "Файл проєкту пошкоджений або має інший формат.",
    "error.unsupported_schema": "Файл проєкту створено іншою версією застосунку.",
    "error.ffmpeg_not_found": "ffmpeg не знайдено. Перевірте шлях у меню «Налаштування».",
    "error.audio_not_set": "Спершу оберіть аудіофайл.",
    "error.audio_unreadable": "Аудіофайл не читається.",
    "error.output_is_folder": "Замість файлу вказано папку: {detail}",
    "error.output_is_source": "Цей файл потрібен проєкту, його не можна замінити: {detail}",
    "error.empty_fragment": "Тестовий фрагмент починається після кінця аудіо.",
    "error.cancelled": "Рендер скасовано.",
    "error.ffmpeg_failed": "ffmpeg завершився з помилкою. Подробиці в журналі.",
    "error.disk_full": "Немає місця на диску.",
    "error.output_locked": "Старе відео відкрите в іншій програмі. Нове збережено тут: {detail}",
    "error.file_error": "Не вдалося прочитати або записати файл.",
    "error.unexpected": "Несподівана помилка.",
    "error.invalid_settings": "Виправте налаштування, позначені під переглядом.",
}

# The English texts and the language switch come in stage 6.
STRINGS = {"uk": UK}
_language = "uk"


def tr(key: str, **values: object) -> str:
    return STRINGS[_language][key].format(**values)


def field_label(path: str) -> str:
    """Return a label like «Хвиля: Колір» for a config path like `wave.color`."""
    texts = STRINGS[_language]
    section, _, name = path.rpartition(".")
    key = f"field.block.{name}" if section.startswith("text.") else f"field.{path}"
    if key not in texts:
        return path
    return f"{texts[f'field.{section}']}: {texts[key]}" if section else texts[key]


def warning_text(warning: ConfigWarning) -> str:
    return tr(f"warning.{warning.code}", field=field_label(warning.field), detail=warning.detail)


def warnings_text(warnings: Iterable[ConfigWarning]) -> str:
    return "\n".join(map(warning_text, warnings))


def error_text(error: Exception) -> str:
    code = getattr(error, "code", None)
    if code is None:
        code = "file_error" if isinstance(error, OSError) else "unexpected"
        if getattr(error, "errno", None) == errno.ENOSPC:
            code = "disk_full"
    return tr(f"error.{code}", detail=getattr(error, "detail", ""))
