"""Mission 006 uses the archived Mission 005 request builders on a new pinned binary."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0,str(LAB/'mission-005'))
from runtime import engine
import cat_optimizer as cat
import bear_optimizer as bear

REV = 'fe67265b77c8c5ccda0ca425a96d56590222aee1'
SOURCE = LAB/'.engine/mission-006'
CLI = LAB/'.engine/bin/wowsimcli-m006'
engine.SOURCE = SOURCE
engine.CLI = CLI
engine.LOCK = engine.load(HERE/'ENGINE_LOCK.json')
bear.RUNS = HERE/'runs'
