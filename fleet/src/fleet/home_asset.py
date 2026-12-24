"""A Home lefordított felületének fájljai."""
from pathlib import Path
from urllib.parse import unquote


def asset(ui, url_path):
    """Fájl a felület mappájából, vagy None. Linken és `..`-on át sem lép ki belőle."""
    root = Path(ui).resolve()
    name = unquote(url_path).lstrip("/") or "home.html"
    if "\0" in name or "\\" in name:
        return None
    path = (root / name).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None
