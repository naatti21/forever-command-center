"""Local SavedVariables bridge for Forever Command Center."""
from pathlib import Path

try:
    __version__ = (Path(__file__).resolve().parents[1] / "VERSION").read_text(encoding="utf-8").strip()
except OSError:
    __version__ = "0.0.0"
