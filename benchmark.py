"""Measure HTTP handler latency against an isolated SQLite DB."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import math
import platform
import statistics
import time

from harness import LocalApp
from workload import prepare, step, EXPECTED, DESCRIPTION


def main():
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--transport", choices=("memory", "http"), default="memory")
    args = parser.parse_args()
    if not 1 <= args.requests <= 10000 or not 1 <= args.workers <= 32:
        parser.error("Use 1–10000 iterations and 1–32 workers")

    with LocalApp(args.transport) as app, ThreadPoolExecutor(args.workers) as clients:
        prepare(app)
        for i in range(10):
            step(app, i + args.requests)

        def run(i):
            start = time.perf_counter()
            status = step(app, i)
            return (time.perf_counter() - start) * 1000, status

        start = time.perf_counter()
        results = list(clients.map(run, range(args.requests)))
        duration = time.perf_counter() - start
    latencies = sorted(ms for ms, _ in results)
    statuses = Counter(code for _, code in results)
    print(json.dumps({"workload":DESCRIPTION, "platform":platform.platform(),
                      "transport":args.transport, "python":platform.python_version(), "workers":args.workers,
                      "iterations":args.requests, "warmup_iterations":10,
                      "iterations_per_second":round(args.requests / duration, 1),
                      "p50_ms":round(statistics.median(latencies), 3),
                      "p95_ms":round(latencies[math.ceil(len(latencies)*.95)-1], 3),
                      "statuses":dict(statuses)}, indent=2))
    if set(statuses) != {EXPECTED}:
        raise SystemExit("Unexpected HTTP statuses")


if __name__ == "__main__":
    main()
