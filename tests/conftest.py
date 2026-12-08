import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import os
os.environ.setdefault("NFL_AUTO_REFRESH", "0")      # tests never start the background refresher
