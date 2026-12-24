"""Errors shown to the user. The UI turns `code` into a translated message."""


class AudiogramError(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


class RenderError(AudiogramError):
    """The video cannot be rendered."""
