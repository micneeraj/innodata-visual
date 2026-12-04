"""Central settings for the Visual Task Factory pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
TASK_DIR = ROOT / "tasks"
IMAGE_DIR = TASK_DIR / "images"
RESULTS_DIR = ROOT / "results"
DASHBOARD_DIR = RESULTS_DIR / "dashboard"

# Dataset: US Census Bureau, Vintage 2023 city/town population totals
CENSUS_URL = ("https://www2.census.gov/programs-surveys/popest/datasets/"
              "2020-2023/cities/totals/sub-est2023.csv")
CENSUS_CSV = DATA_DIR / "sub-est2023.csv"
CENSUS_SOURCE_JSON = DATA_DIR / "source.json"
CENSUS_FIELDS_USED = ["SUMLEV", "STATE", "PLACE", "NAME", "STNAME", "FUNCSTAT",
                      "POPESTIMATE2022", "POPESTIMATE2023"]

# Case generation
SEED = 20261204
QUESTION = "Which city had the largest decline from 2022 to 2023?"
GROUP_SIZES = (4, 5, 6)
POP_MIN, POP_MAX = 5_000, 500_000        # comparable mid-sized places
SIMILARITY_BAND = 0.15                    # group members within +/-15% of an anchor
MIN_RESOLVABLE_FRAC = 0.015               # gaps below 1.5% of axis max are unreadable
PILOT_CASES = 10

# Chart rendering
FIG_SIZE = (12, 8)
DPI = 100
BACKGROUND = "#ffffff"
GRID_COLOUR = "#e3e3e3"
SERIES_2022 = "#1f4e8c"                   # fixed in every level
SERIES_2023_CLEAR = "#d95f02"
LEVEL_TARGET_DE = {"close": 12.0, "very_close": 4.0, "extreme": 2.0}
LEVELS = ["clear", "close", "very_close", "extreme"]
LEVEL_LABEL = {"clear": "Clear", "close": "Close", "very_close": "Very close", "extreme": "Extreme"}
SERIES_ORDERS = ("2022", "2023")          # which series sits on the left bar; chosen per case
DESIGN_VERSION = "v2-randomised-series-order"  # part of the cache key; v1 answers are not reused

# Vision model
PROVIDER = "gemini"
MODEL_ID = "gemini-3.1-flash-lite"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_ID}:generateContent"
TEMPERATURE = 0
MAX_OUTPUT_TOKENS = 256
MAX_RETRIES = 2
BACKOFF_SECONDS = (2, 4)
RETRYABLE_HTTP = {429, 500, 502, 503, 504}
REQUEST_TIMEOUT = 120
CONCURRENCY = 1                # independent fresh requests in flight at once
ANSWER_PROMPT = ('{question}\nAnswer with JSON only, in the form '
                 '{{"city": "<city name exactly as written on the x-axis>"}}.')
