"""Central configuration: paths and evaluation settings.

All paths are resolved relative to this file, so the backend works from any
working directory.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"

# HCP CPI files: base 2017=100 (city x COICOP, 2017-01 onward) and the
# former base 2006=100 (national, 2007-2017), used to extend the history.
IPC_2017_PATH = DATA_DIR / "ipc_base2017.xlsx"
IPC_2006_PATH = DATA_DIR / "ipc_base2006.xlsx"

# API
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

# Evaluation protocol (rolling-origin backtest)
SEASONAL_PERIOD = 12
N_ORIGINS = 48            # number of monthly forecast origins in the backtest
MAX_HORIZON = 12          # forecast up to 12 months ahead from each origin
REPORT_HORIZONS = [1, 3, 6, 12]
INTERVAL_LEVELS = [80, 95]
FUTURE_HORIZON = 12
RANDOM_SEED = 42
