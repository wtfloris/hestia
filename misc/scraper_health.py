#!/usr/bin/env python3
"""Find scrapers that are completely broken, from hestia.log. Prints JSON; exits 1 if there are any.

A scraper that still works some of the time is not reported.

Only scraper run results are reported, never other log lines (those can contain user details).

Optional config, per agency:
    {"example": {"mode": "best_effort", "max_days_without_success": 3}}
A best_effort agency may fail as often as it likes, as long as something gets through now and then.
"""
import argparse
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+ \[(\w+)\] \[([^\]]+)\]: (.*)")
TARGET = re.compile(r"^\[(\S+) \((\d+)\)\] (.*)")
PARSED = re.compile(r"^Parsed (\d+) homes, (\d+) new")
STATUS = re.compile(r"status code.*?: (\d{3})")

MIN_RUNS = 12           # too few runs to judge (about an hour)
STOPPED_AFTER = timedelta(hours=2)
LOG_STALE_AFTER = timedelta(minutes=30)


@dataclass
class Run:
    time: datetime
    errors: list[str] = field(default_factory=list)
    targets: set[int] = field(default_factory=set)
    parsed: int | None = None   # None: not logged (older versions, or the run failed)
    skipped: bool = False

    @property
    def success(self) -> bool:
        return not self.errors and self.parsed != 0


def error_kind(message: str) -> str:
    status = STATUS.search(message)
    return f"HTTP {status.group(1)}" if status else message[:120]


def read_runs(lines) -> tuple[dict[str, list[Run]], dict[str, datetime], datetime | None]:
    runs: dict[str, list[Run]] = defaultdict(list)
    pending: dict[str, Run] = {}
    disabled: dict[str, datetime] = {}
    newest = None
    for line in lines:
        match = LINE.match(line)
        if not match:
            continue
        time = datetime.fromisoformat(match.group(1))
        level, agency, message = match.group(2), match.group(3), match.group(4)
        newest = time
        if message.startswith("No (enabled) targets"):
            disabled[agency] = time
            continue
        if message.startswith("Scrape took"):
            run = pending.pop(agency, Run(time))
            run.time = time
            if not run.skipped:
                runs[agency].append(run)
            continue
        if " skip: " in message:
            pending.setdefault(agency, Run(time)).skipped = True
            continue
        target = TARGET.match(message)
        if not target or target.group(1) != agency:
            continue
        run = pending.setdefault(agency, Run(time))
        parsed = PARSED.match(target.group(3))
        if parsed:
            run.parsed = (run.parsed or 0) + int(parsed.group(1))
        elif level == "ERROR":
            run.errors.append(error_kind(target.group(3)))
            run.targets.add(int(target.group(2)))
    return runs, disabled, newest


def check_agency(runs: list[Run], config: dict, now: datetime, disabled_at: datetime | None) -> dict | None:
    last_run = runs[-1].time
    if disabled_at and disabled_at > last_run:
        return None     # switched off on purpose

    day_ago = now - timedelta(hours=24)
    recent = [run for run in runs if run.time > day_ago]
    failed = [run for run in recent if run.errors]
    last_success = next((run.time for run in reversed(runs) if run.success), None)
    since_success = [run for run in runs if last_success is None or run.time > last_success]
    problem = None

    if now - last_run > STOPPED_AFTER:
        problem = "stopped"
    elif config.get("mode") == "best_effort":
        # Count days with runs, so time during which the target was disabled does not count
        days = len({run.time.date() for run in since_success})
        if days > config.get("max_days_without_success", 3):
            problem = "no_success"
    elif len(recent) >= MIN_RUNS:
        counts = [run.parsed for run in recent if run.parsed is not None]
        earlier = [run.parsed for run in runs if run.parsed is not None and run.time <= day_ago]
        if len(failed) == len(recent):
            problem = "down"
        elif counts and not any(counts) and any(earlier):
            problem = "empty"
    if not problem:
        return None

    return {
        "problem": problem,
        "mode": config.get("mode", "normal"),
        "target_ids": sorted(set().union(*(run.targets for run in recent))) if recent else [],
        "runs_24h": len(recent),
        "failed_24h": len(failed),
        "errors_24h": dict(Counter(error for run in recent for error in run.errors).most_common(5)),
        "last_run": last_run.isoformat(sep=" "),
        "last_success": last_success.isoformat(sep=" ") if last_success else None,
        "failing_since": since_success[0].time.isoformat(sep=" ") if since_success else None,
    }


def log_lines(log_dir: Path, now: datetime, archive_days: int):
    """The current log, preceded by recent archives: the log starts over every month."""
    for archive in sorted(log_dir.glob("hestia.log.*.gz")):
        rotated = datetime.strptime(archive.name.split(".")[2], "%Y%m%d")
        if rotated > now - timedelta(days=archive_days):
            with gzip.open(archive, "rt", errors="replace") as file:
                yield from file
    with open(log_dir / "hestia.log", errors="replace") as file:
        yield from file


def check(lines, config: dict, now: datetime) -> dict:
    runs, disabled, newest = read_runs(lines)
    report = {"checked_at": now.isoformat(sep=" ", timespec="seconds"), "log_stale": False, "issues": {}}
    if newest is None or now - newest > LOG_STALE_AFTER:
        # Without fresh logs every scraper would look stopped
        report["log_stale"] = True
        report["newest_log_line"] = newest.isoformat(sep=" ") if newest else None
        return report
    for agency in sorted(runs):
        issue = check_agency(runs[agency], config.get(agency, {}), now, disabled.get(agency))
        if issue:
            report["issues"][agency] = issue
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log_dir", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--archive-days", type=int, default=45)
    args = parser.parse_args()
    config = json.loads(args.config.read_text()) if args.config else {}
    now = datetime.now(timezone.utc).replace(tzinfo=None)  # the log is in UTC
    report = check(log_lines(args.log_dir, now, args.archive_days), config, now)
    print(json.dumps(report, indent=2))
    return 1 if report["issues"] or report["log_stale"] else 0


if __name__ == "__main__":
    sys.exit(main())
