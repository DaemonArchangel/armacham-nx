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

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path")
    args = parser.parse_args()
    with open(args.csv_path, newline="", encoding="utf-8") as file:
        print(json.dumps(summarize(csv.DictReader(file)), indent=2))

if __name__ == "__main__":
    main()
