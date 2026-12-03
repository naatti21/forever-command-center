"""Route the reusable Mission 002 request and statistics code to the Mission 005 lock."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB / "mission-002"))
import engine

engine.LOCK = engine.load(HERE / "ENGINE_LOCK.json")
engine.SOURCE = LAB / ".engine/mission-005"
engine.CLI = LAB / ".engine/bin/wowsimcli-m005"
engine.CACHE = HERE / "factorial-runs"
