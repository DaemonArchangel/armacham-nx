#!/usr/bin/env python3
"""Compare repeated, matched Armacham swap traces without pooling unequal runs."""
import argparse
import csv
import importlib.util
import json
import math
from pathlib import Path
import statistics

_spec = importlib.util.spec_from_file_location(
    "frame_trace", Path(__file__).with_name("analyze-frame-trace.py"))
_trace = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_trace)

CONDITIONS = ("title", "scene", "device", "mode", "cpu_mhz", "gpu_mhz",
              "memory_mhz", "cache_state", "settings_sha256", "profile_mode",
              "pgo_mode", "driver_sha256")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def window(rows, start_s, duration_s):
    _trace.summarize(rows)
    begin, end = round(start_s * 1e6), round((start_s + duration_s) * 1e6)
    require(int(rows[-1]["elapsed_us"]) >= end, "capture ends before requested window")
    # Retain only complete intervals within the common wall-clock window.
    selected = [r for r in rows[1:]
                if int(r["elapsed_us"]) - int(r["interval_us"]) >= begin
                and int(r["elapsed_us"]) <= end]
    require(len(selected) >= 2, "fewer than two complete intervals in window")
    anchor = int(selected[0]["elapsed_us"]) - int(selected[0]["interval_us"])
    first = dict(selected[0], swap=str(int(selected[0]["swap"]) - 1),
                 elapsed_us="0", interval_us="0")
    return [first] + [dict(r, elapsed_us=str(int(r["elapsed_us"]) - anchor))
                      for r in selected]

def run_metrics(rows):
    s = _trace.summarize(rows)
    n = s["intervals"]
    m = {k: s[k] for k in ("mean_swap_fps", "p50_ms", "p95_ms", "p99_ms", "max_ms")}
    for threshold in (34, 50, 100):
        m[f"over_{threshold}ms_pct"] = 100 * s[f"over_{threshold}ms"] / n
    return m

def compare(manifest, root):
    start, duration = manifest["start_s"], manifest["duration_s"]
    require(all(isinstance(x, (float, int)) and not isinstance(x, bool)
                and math.isfinite(x) for x in (start, duration))
            and start >= 0 and duration > 0, "invalid analysis window")
    pairs = manifest["pairs"]
    require(len(pairs) >= 3, "at least three matched pairs required")
    builds = manifest["builds"]
    require(all(isinstance(builds.get(k), str) and builds[k].strip()
                for k in ("baseline", "candidate"))
            and builds["baseline"] != builds["candidate"], "distinct build IDs required")
    ids, used_paths, results = set(), set(), []
    shared_conditions, schema = None, None
    for pair in pairs:
        pair_id = pair["id"]
        require(isinstance(pair_id, str) and pair_id.strip() and pair_id not in ids,
                "missing or duplicate pair ID")
        ids.add(pair_id)
        metrics = {}
        for role in ("baseline", "candidate"):
            run = pair[role]
            require(run["build"] == builds[role], f"{pair_id}: wrong {role} build")
            conditions = run["conditions"]
            require(all(k in conditions and conditions[k] not in (None, "")
                        for k in CONDITIONS), f"{pair_id}: incomplete conditions")
            if shared_conditions is None:
                shared_conditions = conditions
            require(conditions == shared_conditions, f"{pair_id}: unmatched conditions")
            path = (root / run["csv"]).resolve()
            require(path not in used_paths, f"{pair_id}: trace reused")
            used_paths.add(path)
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                require(reader.fieldnames is not None, "empty CSV")
                current_schema = tuple(reader.fieldnames)
                if schema is None:
                    schema = current_schema
                require(current_schema == schema, f"{pair_id}: mismatched CSV schema")
                rows = list(reader)
            metrics[role] = run_metrics(window(rows, start, duration))
        delta = {k: metrics["candidate"][k] - v for k, v in metrics["baseline"].items()}
        results.append(dict(id=pair_id, **metrics, delta=delta))
    summary = {}
    for key in results[0]["delta"]:
        baseline = [r["baseline"][key] for r in results]
        candidate = [r["candidate"][key] for r in results]
        delta = [r["delta"][key] for r in results]
        relative = [100 * d / b for d, b in zip(delta, baseline) if b != 0]
        summary[key] = {
            "baseline_median": statistics.median(baseline),
            "candidate_median": statistics.median(candidate),
            "paired_delta_median": statistics.median(delta),
            "paired_delta_min": min(delta), "paired_delta_max": max(delta),
            "paired_relative_pct_median": statistics.median(relative)
                if len(relative) == len(delta) else None,
            "improved_pairs": sum(d > 0 if key == "mean_swap_fps" else d < 0 for d in delta),
        }
    return dict(builds=builds, conditions=shared_conditions, start_s=start,
                duration_s=duration, pair_count=len(results), summary=summary, pairs=results,
                caveat="Descriptive paired differences, not statistical significance. "
                       "Swap FPS is not display scanout. Conditions are user-reported.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    args = p.parse_args()
    print(json.dumps(compare(json.loads(args.manifest.read_text(encoding="utf-8")),
                             args.manifest.resolve().parent), indent=2))

if __name__ == "__main__":
    main()
