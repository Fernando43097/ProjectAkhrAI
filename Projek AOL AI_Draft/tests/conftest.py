import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import os

os.environ.setdefault("TRAFFIC_OFFLINE", "1")  # test tidak boleh akses internet
