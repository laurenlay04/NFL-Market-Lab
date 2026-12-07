"""One place for every location, anchored to the project folder so commands work from anywhere inside it."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = Path(__file__).resolve().parent
DB_PATH = str(ROOT / "nfl_market.db")      # your data; git-ignored
DATA = ROOT / "data"                       # journals and other small tracked data files
EXPERIMENTS = ROOT / "experiments"         # hypothesis-lab results and LOG.md
DOCS = ROOT / "docs"
STATIC = PKG / "static"
GUIDE_JSON = PKG / "guide.json"
