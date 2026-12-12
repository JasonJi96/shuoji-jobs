"""Collect, screen, and store internship postings."""

from __future__ import annotations

import argparse
import os
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from scanner.filter import screen
from scanner.schedule import resolve_lookback, should_skip
from scanner.sources import graduan, hiredly, jobstreet, linkedin, prosple
from scanner.store import collapse, dump_json, load_json, merge_jobs

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ORDER = ("linkedin", "hiredly", "jobstreet", "prosple", "graduan")


def load_rules(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def redact(message: str, token: str) -> str:
    text = message.replace(token, "***") if token else message
    text = " ".join(text.split())
    return text[:500]


def collect(rules: dict[str, Any], lookback_days: int, token: str) -> dict[str, dict[str, Any]]:
    reports: dict[str, dict[str, Any]] = {}
    raw_by_source = {
        "linkedin": lambda: linkedin.fetch(rules, lookback_days, token),
        "hiredly": lambda: hiredly.fetch(rules, lookback_days, token),
        "jobstreet": lambda: jobstreet.fetch(rules, lookback_days, token),
        "prosple": lambda: prosple.fetch(rules, lookback_days, token),
        "graduan": lambda: graduan.fetch(lookback_days),
    }
    for name in SOURCE_ORDER:
        print(f"开始 {name}", flush=True)
        try:
            rows, error = raw_by_source[name]()
        except Exception:
            rows = []
            error = traceback.format_exc(limit=1)
        error = redact(error, token)
        kept = []
        for row in rows:
            screened = screen(row, rules)
            if screened:
                kept.append(screened)
        reports[name] = {"fetched": len(rows), "kept": len(kept), "error": error, "rows": kept}
        print(f"完成 {name}: 抓到 {len(rows)}，留下 {len(kept)}" + (f"，{error}" if error else ""), flush=True)
    return reports


def run(rules_path: Path, data_dir: Path, lookback_days: int | None, scheduled: bool) -> int:
    rules = load_rules(rules_path)
    state_path = data_dir / "state.json"
    jobs_path = data_dir / "jobs.json"
    state = load_json(state_path, {"last_success_at": None, "last_lookback_days": None, "interval_days": 3, "runs": []})
    now = datetime.now(timezone.utc)
    if should_skip(rules, state, scheduled, now):
        print("距上次成功不足 3 天，这次定时扫描跳过。", flush=True)
        return 0

    lookback = resolve_lookback(rules, state, lookback_days)
    token = os.environ.get("APIFY_TOKEN", "").strip()
    started = now.isoformat()
    reports = collect(rules, lookback, token)
    incoming = collapse([row for report in reports.values() for row in report["rows"]], rules)
    existing = load_json(jobs_path, [])
    if isinstance(existing, dict):
        existing = existing.get("jobs") or []
    merged = merge_jobs(existing, incoming, now)

    any_ok = any(not report["error"] for report in reports.values())
    finished = datetime.now(timezone.utc).isoformat()
    run_record = {
        "started_at": started,
        "finished_at": finished,
        "trigger": "schedule" if scheduled else "manual",
        "lookback_days": lookback,
        "sources": {
            name: {"fetched": reports[name]["fetched"], "kept": reports[name]["kept"], "error": reports[name]["error"]}
            for name in SOURCE_ORDER
        },
        "kept_total": len(incoming),
        "stored_total": len(merged),
    }
    runs = list(state.get("runs") or [])
    runs.append(run_record)
    state = {
        "last_success_at": finished if any_ok else state.get("last_success_at"),
        "last_lookback_days": lookback if any_ok else state.get("last_lookback_days"),
        "interval_days": int(rules.get("interval_days") or 3),
        "runs": runs[-20:],
    }
    dump_json(jobs_path, merged)
    dump_json(state_path, state)
    print(f"库存 {len(merged)} 条，本轮新筛出 {len(incoming)} 条。", flush=True)
    return 0 if any_ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="扫描吉隆坡酒旅实习岗位")
    parser.add_argument("--lookback-days", type=int, default=None)
    parser.add_argument("--scheduled", action="store_true")
    parser.add_argument("--rules", type=Path, default=ROOT / "profile" / "rules.yaml")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "web" / "data")
    args = parser.parse_args(argv)
    return run(args.rules, args.data_dir, args.lookback_days, args.scheduled)


if __name__ == "__main__":
    raise SystemExit(main())
