from unicodedata import category

from pydantic import SecretStr

MAX_OFFSET = 10_000


def _valid_text(value: str, allowed_controls: str = "") -> str:
    if any(category(char) in {"Cc", "Cs"} and char not in allowed_controls for char in value):
        raise ValueError("Unsupported text character")
    return value


def single_line(value: str) -> str:
    return _valid_text(value)


def multiline(value: str) -> str:
    return _valid_text(value, "\t\r\n")


def secret_text(value: SecretStr) -> SecretStr:
    _valid_text(value.get_secret_value())
    return value
