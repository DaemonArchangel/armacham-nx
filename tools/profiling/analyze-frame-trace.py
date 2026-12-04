#!/usr/bin/env python3
"""Summarize a bounded Armacham swap trace; swap intervals and optional observed GPU submission spans, not display scanout."""
import argparse
import csv
import json
import math
import statistics

def summarize(rows):
    samples = list(rows)
    if len(samples) < 2:
        raise ValueError("need at least two swap records")
    times = [int(row["interval_us"]) for row in samples[1:]]
    elapsed = [int(row["elapsed_us"]) for row in samples]
    swaps = [int(row["swap"]) for row in samples]
    if elapsed[0] != 0 or int(samples[0]["interval_us"]) != 0:
        raise ValueError("invalid initial record")
    if any(t <= 0 for t in times) or any(
        b-a != t for a,b,t in zip(elapsed, elapsed[1:], times)
    ) or any(b-a != 1 for a,b in zip(swaps, swaps[1:])):
        raise ValueError("invalid or discontinuous swap trace")
    ordered = sorted(times)
    percentile = lambda p: ordered[math.ceil(p * len(ordered)) - 1] / 1000
    result = {
        "intervals": len(times),
        "duration_s": sum(times)/1e6,
        "mean_swap_fps": round(1e6/statistics.mean(times), 3),
        "p50_ms": percentile(.5), "p95_ms": percentile(.95),
        "p99_ms": percentile(.99), "max_ms": max(times)/1000,
        "over_34ms": sum(t > 34000 for t in times),
        "over_50ms": sum(t > 50000 for t in times),
        "over_100ms": sum(t > 100000 for t in times),
    }
    metrics = ("packets", "packet_words", "draws", "resolves", "wait_calls",
               "wait_timeouts", "wait_us", "pace_us", "swap_cpu_us")
    renderer_metrics = ("pipeline_hits", "pipeline_pending", "pipeline_requests", "pipeline_builds", "pipeline_build_us", "shader_requests", "shader_builds", "shader_build_us", "draw_skips", "vertex_index_hash_bytes", "vertex_upload_bytes", "index_upload_bytes", "texture_uploads", "texture_upload_bytes", "texture_hash_bytes", "texture_pending", "texture_resolved_hits")
    present = [key for key in metrics if key in samples[0]]
    if present and len(present) != len(metrics):
        raise ValueError("incomplete extended trace schema")
    if present:
        result["ring_work"] = {}
        for key in metrics:
            values = [int(row[key]) for row in samples[1:]]
            if any(v < 0 for v in values):
                raise ValueError("negative counter: " + key)
            result["ring_work"][key] = {
                "total": sum(values), "mean": round(statistics.mean(values), 3),
                "max": max(values),
                "p99": sorted(values)[math.ceil(.99*len(values))-1],
            }
    renderer_present = [key for key in renderer_metrics if key in samples[0]]
    if renderer_present and len(renderer_present) != len(renderer_metrics):
        raise ValueError("incomplete renderer trace schema")
    if renderer_present:
        result["renderer_work"] = {}
        for key in renderer_metrics:
            values = [int(row[key]) for row in samples[1:]]
            if any(v < 0 for v in values):
                raise ValueError("negative counter: " + key)
            result["renderer_work"][key] = {
                "total": sum(values), "mean": round(statistics.mean(values), 3),
                "max": max(values),
                "p99": sorted(values)[math.ceil(.99*len(values))-1],
            }
    submission_metrics = ("queue_submits", "queue_submit_errors", "gpu_samples", "gpu_span_ns", "gpu_query_misses", "fence_wait_calls", "fence_wait_us", "fence_wait_errors", "record_drain_us", "upload_wait_us", "stream_pressure_events")
    submission_present = [key for key in submission_metrics if key in samples[0]]
    if submission_present and len(submission_present) != len(submission_metrics):
        raise ValueError("incomplete submission trace schema")
    if submission_present:
        result["submission_work"] = {}
        for key in submission_metrics:
            values = [int(row[key]) for row in samples[1:]]
            if any(v < 0 for v in values):
                raise ValueError("negative counter: " + key)
            result["submission_work"][key] = {
                "total": sum(values), "mean": round(statistics.mean(values), 3),
                "max": max(values),
                "p99": sorted(values)[math.ceil(.99*len(values))-1],
            }
        count = result["submission_work"]["gpu_samples"]["total"]
        result["mean_observed_gpu_span_ms"] = (
            result["submission_work"]["gpu_span_ns"]["total"] / count / 1e6
            if count else None)
    return result

def hitch_analysis(rows, threshold_ms=50, limit=20):
    """Compare intervals, not inferred causes. All metric groups are optional."""
    rows = list(rows)
    summarize(rows)  # validate continuity and known schema
    if not math.isfinite(threshold_ms) or threshold_ms <= 0 or limit < 0:
        raise ValueError("invalid hitch threshold or limit")
    intervals = rows[1:]
    slow = [r for r in intervals if int(r["interval_us"]) > threshold_ms * 1000]
    normal = [r for r in intervals if int(r["interval_us"]) <= threshold_ms * 1000]
    columns = [k for k in rows[0] if k not in ("swap", "elapsed_us", "interval_us", "vblank")]
    comparisons = {}
    for key in columns:
        try:
            a = [int(r[key]) for r in slow]
            b = [int(r[key]) for r in normal]
        except (ValueError, TypeError):
            continue  # ignore future nonnumeric annotations
        if not a or not b:
            continue
        sa, sb = statistics.mean(a), statistics.mean(b)
        comparisons[key] = {
            "slow_mean": round(sa, 3), "normal_mean": round(sb, 3),
            "difference": round(sa - sb, 3),
            "ratio": round(sa / sb, 3) if sb else None,
        }
    worst = sorted(slow, key=lambda r: int(r["interval_us"]), reverse=True)[:limit]
    return {
        "threshold_ms": threshold_ms, "slow_count": len(slow),
        "normal_count": len(normal),
        "slow_interval_share_pct": round(100 * len(slow) / len(intervals), 3),
        "slow_time_share_pct": round(100 * sum(int(r["interval_us"]) for r in slow)
                                     / sum(int(r["interval_us"]) for r in intervals), 3),
        "metric_comparison": comparisons,
        "worst_intervals": [
            {k: int(v) for k, v in r.items() if isinstance(v, (int, str)) and str(v).isdigit()}
            for r in worst
        ],
        "caveat": "Correlation only; asynchronous completions are attributed when observed.",
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path")
    parser.add_argument("--hitch-ms", type=float, default=50)
    parser.add_argument("--worst", type=int, default=20)
    args = parser.parse_args()
    with open(args.csv_path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    result = summarize(rows)
    result["hitches"] = hitch_analysis(rows, args.hitch_ms, args.worst)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
