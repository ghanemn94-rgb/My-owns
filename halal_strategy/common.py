"""Shared paths. Raw data lives outside git (HALAL_DATA env var)."""
import os, pathlib
ROOT = pathlib.Path(__file__).resolve().parent
DATA = pathlib.Path(os.environ.get("HALAL_DATA", ROOT / "data"))
SP500 = pathlib.Path(os.environ.get("SP500_REPO", "/home/user/fja05680/sp500"))
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
for d in ("yahoo", "crypto", "sec", "dolt"):
    (DATA / d).mkdir(parents=True, exist_ok=True)
