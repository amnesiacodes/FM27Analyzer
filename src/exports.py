"""Dışa aktarma eklentisinin klasöründeki en yeni kadro dosyasını bulur."""
from __future__ import annotations

import os
from pathlib import Path

_SUBFOLDER = Path("Sports Interactive") / "Football Manager 27" / "exports"
_DOCUMENTS = ("Documents", "OneDrive/Documents", "OneDrive/Belgeler", "Belgeler")


def export_folders() -> list[Path]:
    """FM27_EXPORTS ortam değişkeni verilmişse yalnızca o klasöre bakılır."""
    if custom := os.environ.get("FM27_EXPORTS"):
        return [Path(custom)]
    return [Path.home() / documents / _SUBFOLDER for documents in _DOCUMENTS]


def latest_export() -> Path | None:
    files = [f for folder in export_folders() if folder.is_dir() for f in folder.glob("*.html")]
    return max(files, key=lambda f: f.stat().st_mtime, default=None)
