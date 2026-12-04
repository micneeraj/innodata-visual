"""Census city population data: loading, validation, ground truth and case generation.

Ground truth is computed only from the source population columns, with plain
arithmetic and a minimum-gap rule. No model or AI output is used here."""
import bisect
import csv
import hashlib
import io
import math
import random
import re
from collections import Counter

from . import config

REQUIRED_FIELDS = ["SUMLEV", "STATE", "PLACE", "NAME", "STNAME", "FUNCSTAT",
                   "POPESTIMATE2022", "POPESTIMATE2023"]

_DESIGNATOR = re.compile(
    r"\s*\(balance\)\s*$"
    r"|\s+(city and borough|consolidated government|metropolitan government|city|town|"
    r"village|borough|municipality|cdp|township|corporation)\s*$",
    re.IGNORECASE,
)


def display_name(raw_name):
    """'Abbeville city' -> 'Abbeville'; 'Nashville-Davidson metropolitan government (balance)' -> 'Nashville-Davidson'."""
    name = raw_name.strip()
    for _ in range(4):
        m = _DESIGNATOR.search(name)
        if not m:
            break
        name = name[:m.start()].strip()
    return name


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_places(path):
    """Open the Census CSV, verify the fields exist, and return usable place rows."""
    raw = path.read_bytes()
    try:
        text, encoding = raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        text, encoding = raw.decode("latin-1"), "latin-1"
    reader = csv.DictReader(io.StringIO(text))
    missing = [f for f in REQUIRED_FIELDS if f not in (reader.fieldnames or [])]
    if missing:
        raise RuntimeError(f"Census file is missing fields: {missing}")

    stats = Counter()
    rows = []
    for line_no, r in enumerate(reader, start=2):
        stats["rows_read"] += 1
        if r["SUMLEV"] != "162":
            stats["not_place_level"] += 1
            continue
        stats["place_rows"] += 1
        if r["FUNCSTAT"] != "A":
            stats["not_active_function_status"] += 1
            continue
        s22, s23 = r["POPESTIMATE2022"].strip(), r["POPESTIMATE2023"].strip()
        if not s22 or not s23:
            stats["excluded_missing_value"] += 1
            continue
        try:
            v22, v23 = int(s22), int(s23)
        except ValueError:
            stats["excluded_unparseable_value"] += 1
            continue
        if v22 <= 0 or v23 <= 0:
            stats["excluded_nonpositive"] += 1
            continue
        if not (config.POP_MIN <= v22 <= config.POP_MAX):
            stats["outside_population_band"] += 1
            continue
        rows.append({
            "uid": f"{r['STATE']}-{r['PLACE']}",
            "state_code": r["STATE"],
            "place_code": r["PLACE"],
            "raw_name": r["NAME"],
            "name": display_name(r["NAME"]),
            "state": r["STNAME"],
            "p2022": v22,
            "p2023": v23,
            "csv_line": line_no,
        })
    rows.sort(key=lambda x: (x["p2022"], x["uid"]))
    return rows, stats, encoding


def nice_axis_max(value):
    """Axis top: ~12% headroom, rounded up to two significant figures."""
    target = value * 1.12
    magnitude = 10 ** (len(str(int(target))) - 2)
    return int(math.ceil(target / magnitude) * magnitude)


def _validate_group(group):
    """Return (None, info) if the group is usable, else (reason, None)."""
    names = [g["name"] for g in group]
    if len(set(names)) < len(names):
        return "duplicate_display_name", None
    changes = [g["p2023"] - g["p2022"] for g in group]
    if len(set(changes)) < len(changes):
        return "tie_in_changes", None
    lowest = min(changes)
    if lowest >= 0:
        return "no_decline_in_group", None
    axis = nice_axis_max(max(max(g["p2022"], g["p2023"]) for g in group))
    min_px_units = config.MIN_RESOLVABLE_FRAC * axis
    ordered = sorted(changes)
    if -lowest < min_px_units:
        return "answer_change_below_resolution", None
    if ordered[1] - lowest < min_px_units:
        return "answer_gap_below_resolution", None
    answer_idx = changes.index(lowest)
    return None, {"axis_max": axis, "answer_index": answer_idx, "changes": changes,
                  "gap": ordered[1] - lowest}


def generate_cases(rows, n_cases, seed=config.SEED):
    """Deterministically generate the first n valid cases for this seed.
    Returns (cases, exclusion_counts). Prefix-stable: the first k cases do not
    depend on n_cases."""
    rng = random.Random(seed)
    keys = [r["p2022"] for r in rows]
    cases, seen = [], set()
    exclusions = Counter()
    attempts = 0
    max_attempts = 400_000
    while len(cases) < n_cases and attempts < max_attempts:
        attempts += 1
        anchor = rng.choice(rows)
        k = rng.choice(config.GROUP_SIZES)
        lo = bisect.bisect_left(keys, anchor["p2022"] * (1 - config.SIMILARITY_BAND))
        hi = bisect.bisect_right(keys, anchor["p2022"] * (1 + config.SIMILARITY_BAND))
        window = rows[lo:hi]
        if len(window) < k:
            exclusions["window_too_small"] += 1
            continue
        group = rng.sample(window, k)
        key = frozenset(g["uid"] for g in group)
        if key in seen:
            exclusions["duplicate_group"] += 1
            continue
        reason, info = _validate_group(group)
        if reason:
            exclusions[reason] += 1
            continue
        seen.add(key)
        group = group[:]  # keep the sampled order as the chart order
        cases.append(_make_case(len(cases) + 1, group, info))
    if len(cases) < n_cases:
        raise RuntimeError(f"only {len(cases)} valid cases after {attempts} attempts")
    return cases, exclusions, attempts


def _make_case(index, group, info):
    answer = group[info["answer_index"]]
    order_rng = random.Random(f"{config.SEED}-order-{index}")
    return {
        "case_id": f"VTF-{index:03d}",
        "series_left": order_rng.choice(config.SERIES_ORDERS),
        "question": config.QUESTION,
        "expected_answer": answer["name"],
        "expected_change": info["changes"][info["answer_index"]],
        "answer_gap_people": info["gap"],
        "axis_max": info["axis_max"],
        "group_size": len(group),
        "cities": [
            {"name": g["name"], "state": g["state"], "state_code": g["state_code"],
             "place_code": g["place_code"], "raw_name": g["raw_name"],
             "p2022": g["p2022"], "p2023": g["p2023"], "change": c,
             "source_csv_line": g["csv_line"]}
            for g, c in zip(group, info["changes"])
        ],
    }


def case_hash_label(case):
    return "|".join(sorted(c["name"] + c["state"] for c in case["cities"]))
