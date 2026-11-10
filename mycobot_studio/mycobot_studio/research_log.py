"""Research mode: one CSV row per pick attempt, plus switches for the retry and learning ablations.

Settings live under "research" in the vision config file (or POST {"research": {...}} to /api/vision/config):

    enabled       write the CSV (default False; normal use is unchanged)
    condition     free label for the experiment condition, e.g. "C0", "C1", "C2"
    run_id        free label for the run; layout_id: which seeded layout is on the board
    learning      False = do not store calibration points and do not use the learned fit
    max_attempts  how many entries of the retry offset list to try (1 = no retries, up to 13)
    csv_path      where to write; empty = research_trials.csv next to the vision config file

The switches only take effect while research mode is enabled.
"""
import csv
import os
import threading
import time

RESEARCH_DEFAULTS = {
    "enabled": False,
    "condition": "",
    "run_id": "",
    "layout_id": "",
    "learning": True,
    "max_attempts": 13,
    "csv_path": "",
}

FIELDS = [
    "run_id", "condition", "mode", "label", "layout_id", "object_idx", "attempt_idx",
    "detected_u", "detected_v", "target_x", "target_y", "offset_dx", "offset_dy",
    "check_seen", "check_dist_mm", "result", "bin",
    "fit_active", "n_calib_points", "t_start", "t_end", "ground_truth",
]

_lock = threading.Lock()


def research_settings(cfg):
    """The research settings in a vision config, with defaults filled in and types checked."""
    s = dict(RESEARCH_DEFAULTS)
    s.update({k: v for k, v in (cfg.get("research") or {}).items() if k in RESEARCH_DEFAULTS})
    s["enabled"] = bool(s["enabled"])
    s["learning"] = bool(s["learning"])
    try:
        s["max_attempts"] = max(1, int(s["max_attempts"]))
    except (TypeError, ValueError):
        s["max_attempts"] = RESEARCH_DEFAULTS["max_attempts"]
    for k in ("condition", "run_id", "layout_id", "csv_path"):
        s[k] = "" if s[k] is None else str(s[k])
    return s


def csv_path_for(settings, config_path):
    """The CSV file research rows go to."""
    if settings.get("csv_path"):
        return settings["csv_path"]
    return os.path.join(os.path.dirname(os.path.abspath(str(config_path))), "research_trials.csv")


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.2f}"
    if isinstance(v, bool):
        return int(v)
    return "" if v is None else v


def write_attempt(path, row):
    """Append one attempt to the CSV, writing the header first if the file is new or empty."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with _lock:
        new = not os.path.exists(path) or os.path.getsize(path) == 0
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow({k: _fmt(row.get(k)) for k in FIELDS})


def timestamp():
    """Wall-clock time with milliseconds, ISO style, for the t_start / t_end columns."""
    t = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) + f".{int(t * 1000) % 1000:03d}"
