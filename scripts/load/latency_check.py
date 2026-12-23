"""Page latency check against a running server (NFR-032, D-22, D-42).

Target (NFR-032): 95% of common pages load in under 1 second at expected load.
The expected load is 10 users, so the test runs with 20 concurrent signed-in users (twice the expected load).

How it works:
- Each worker signs in once with the account given in LOAD_TEST_EMAIL and LOAD_TEST_PASSWORD (environment
  variables, never written in this file), then requests every page in PAGES for the given number of rounds.
- Latency is measured per request on the client side, including the network. Errors (HTTP 4xx/5xx, timeouts,
  connection failures) count as failures and are reported separately.
- The script exits with status 1 when the 95th percentile of any page, or of all pages together, is not under
  the target, or when there are any errors.

Status: the run against production PostgreSQL is PENDING (DLV-201). It needs the production database
(DLV-007, DLV-091). A run against the local SQLite server only shows the script works; it is not the evidence
for NFR-032. Always pass --label to say which database the run used.

Usage (the server must already run, with demo data seeded):
    set LOAD_TEST_EMAIL=... & set LOAD_TEST_PASSWORD=...
    python scripts/load/latency_check.py --base-url http://127.0.0.1:8000 --label sqlite-local
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.cookiejar
import math
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PAGES = [
    "/",
    "/clients/",
    "/content/",
    "/tasks/",
    "/approvals/",
    "/boosts/",
    "/crm/leads/",
    "/finance/",
    "/accounts/team/",
]
LOGIN_PATH = "/accounts/login/"
TARGET_SECONDS = 1.0
QUANTILE = 0.95
# Sign-in is not a measured page. Password hashing is CPU-bound, so with many workers signing in at once the
# last ones wait a long time; they get their own timeout so that the wait does not count as a failed page.
LOGIN_TIMEOUT = 120.0
CSRF_FIELD = re.compile(r'name="csrfmiddlewaretoken" value="([^"]+)"')


class Worker:
    """One signed-in browser-like session with its own cookies."""

    def __init__(self, base_url: str, email: str, password: str, timeout: float):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.email = email
        self.password = password

    def sign_in(self) -> None:
        with self.opener.open(self.base_url + LOGIN_PATH, timeout=LOGIN_TIMEOUT) as response:
            html = response.read().decode("utf-8", "replace")
        match = CSRF_FIELD.search(html)
        if not match:
            raise RuntimeError("The login page has no CSRF token; is the URL right?")
        form = urllib.parse.urlencode(
            {"csrfmiddlewaretoken": match.group(1), "username": self.email, "password": self.password}
        ).encode()
        request = urllib.request.Request(
            self.base_url + LOGIN_PATH,
            data=form,
            headers={"Referer": self.base_url + LOGIN_PATH},
        )
        with self.opener.open(request, timeout=LOGIN_TIMEOUT) as response:
            if response.geturl().endswith(LOGIN_PATH):
                raise RuntimeError("Sign-in failed: the account in LOAD_TEST_EMAIL was refused.")

    def timed_get(self, path: str) -> tuple[float, bool, str]:
        started = time.perf_counter()
        try:
            with self.opener.open(self.base_url + path, timeout=self.timeout) as response:
                response.read()
                status = response.status
            elapsed = time.perf_counter() - started
            return elapsed, status < 400, f"HTTP {status}"
        except urllib.error.HTTPError as error:
            return time.perf_counter() - started, False, f"HTTP {error.code}"
        except Exception as error:  # timeouts and connection errors are failures, not crashes
            return time.perf_counter() - started, False, type(error).__name__


def run_worker(base_url: str, email: str, password: str, rounds: int, timeout: float):
    worker = Worker(base_url, email, password, timeout)
    results: dict[str, list[tuple[float, bool, str]]] = {page: [] for page in PAGES}
    worker.sign_in()
    for _ in range(rounds):
        for page in PAGES:
            results[page].append(worker.timed_get(page))
    return results


def percentile(values: list[float], quantile: float) -> float:
    """Nearest-rank percentile; with few samples it returns the slowest value."""
    ordered = sorted(values)
    rank = max(1, math.ceil(quantile * len(ordered)))
    return ordered[rank - 1]


def summarize(results: list[dict]) -> tuple[dict, bool]:
    merged: dict[str, list[tuple[float, bool, str]]] = {page: [] for page in PAGES}
    for result in results:
        for page, samples in result.items():
            merged[page].extend(samples)

    rows = {}
    all_times: list[float] = []
    ok = True
    for page, samples in merged.items():
        times = [elapsed for elapsed, _, _ in samples]
        failures = [detail for _, success, detail in samples if not success]
        all_times.extend(times)
        if not times:
            continue
        p95 = percentile(times, QUANTILE)
        page_ok = p95 < TARGET_SECONDS and not failures
        ok = ok and page_ok
        rows[page] = {
            "count": len(times),
            "p50": statistics.median(times),
            "p95": p95,
            "max": max(times),
            "errors": len(failures),
            "error_kinds": sorted(set(failures)),
            "ok": page_ok,
        }

    overall_p95 = percentile(all_times, QUANTILE) if all_times else float("inf")
    ok = ok and overall_p95 < TARGET_SECONDS
    rows["ALL PAGES"] = {
        "count": len(all_times),
        "p50": statistics.median(all_times) if all_times else float("nan"),
        "p95": overall_p95,
        "max": max(all_times) if all_times else float("nan"),
        "errors": sum(1 for r in results for s in r.values() for _, success, _ in s if not success),
        "error_kinds": [],
        "ok": overall_p95 < TARGET_SECONDS,
    }
    return rows, ok


def print_report(rows: dict, ok: bool, label: str, workers: int, rounds: int) -> None:
    print(f"Page latency check (NFR-032). Database: {label}. Workers: {workers}. Rounds: {rounds}.")
    print(f"Target: {int(QUANTILE * 100)}% of requests under {TARGET_SECONDS:.1f} s.")
    print(f"{'page':<18}{'n':>6}{'p50 s':>9}{'p95 s':>9}{'max s':>9}{'errors':>8}  result")
    for page, row in rows.items():
        verdict = "PASS" if row["ok"] else "FAIL"
        print(
            f"{page:<18}{row['count']:>6}{row['p50']:>9.3f}{row['p95']:>9.3f}"
            f"{row['max']:>9.3f}{row['errors']:>8}  {verdict}"
        )
        if row["error_kinds"]:
            print(f"{'':<18}errors: {', '.join(row['error_kinds'])}")
    print("RESULT:", "PASS" if ok else "FAIL")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--workers", type=int, default=20, help="concurrent signed-in users (NFR-032: 2 x 10)")
    parser.add_argument("--rounds", type=int, default=5, help="times each worker requests every page")
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds before a request counts as failed")
    parser.add_argument("--label", required=True, help="database used, e.g. sqlite-local or postgresql-production")
    args = parser.parse_args(argv)

    email = os.environ.get("LOAD_TEST_EMAIL", "")
    password = os.environ.get("LOAD_TEST_PASSWORD", "")
    if not email or not password:
        print("Set LOAD_TEST_EMAIL and LOAD_TEST_PASSWORD (a demo or test account).", file=sys.stderr)
        return 2

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(run_worker, args.base_url, email, password, args.rounds, args.timeout)
            for _ in range(args.workers)
        ]
        results = []
        for future in futures:
            try:
                results.append(future.result())
            except Exception as error:  # a worker that cannot sign in is a failed run
                print(f"Worker failed: {error}", file=sys.stderr)
                return 1

    rows, ok = summarize(results)
    print_report(rows, ok, args.label, args.workers, args.rounds)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
