import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "misc"))

from scraper_health import check

NOW = datetime(2026, 6, 20, 12, 0)


def log(agency, hours, result, start=0):
    """One run every 10 minutes, from `hours` ago until `start` hours ago. result(i) is the line of run i."""
    lines = []
    for i in range((hours - start) * 6):
        time = (NOW - timedelta(hours=hours) + timedelta(minutes=10 * (i + 1))).strftime("%Y-%m-%d %H:%M:%S")
        message = result(i)
        if message:
            lines.append(f"{time},000 {message[0]} [{agency}]: {message[1]}")
        lines.append(f"{time},500 [INFO] [{agency}]: Scrape took 1.00 seconds")
    return lines


def error(agency, code=403):
    return "[ERROR]", f"[{agency} (7)] ConnectionError('Got a non-OK status code: {code}')"


def parsed(agency, count, new=0):
    return "[INFO]", f"[{agency} (7)] Parsed {count} homes, {new} new"


def issues(lines, config=None):
    return check(sorted(lines), config or {}, NOW)["issues"]


def test_healthy_and_occasional_errors_are_ignored():
    assert issues(log("a", 48, lambda i: error("a", 502) if i % 20 == 0 else parsed("a", 5))) == {}


def test_down_reports_start_and_codes():
    lines = log("a", 72, lambda i: parsed("a", 5), start=48) + log("a", 48, lambda i: error("a", 410))
    issue = issues(lines)["a"]
    assert issue["problem"] == "down"
    assert issue["target_ids"] == [7]
    assert issue["errors_24h"] == {"HTTP 410": issue["runs_24h"]}
    assert issue["last_success"] == "2026-06-18 12:00:00"


def test_partial_failure_is_ignored():
    assert issues(log("a", 48, lambda i: parsed("a", 5) if i % 100 == 99 else error("a"))) == {}


def test_empty():
    now_empty = log("a", 72, lambda i: parsed("a", 5), start=24) + log("a", 24, lambda i: parsed("a", 0))
    issue = issues(now_empty)["a"]
    assert (issue["problem"], issue["had_homes_before"]) == ("empty", True)
    issue = issues(log("a", 72, lambda i: parsed("a", 0)))["a"]
    assert (issue["problem"], issue["had_homes_before"]) == ("empty", False)


def test_one_home_is_not_empty():
    assert issues(log("a", 24, lambda i: parsed("a", 1 if i == 50 else 0))) == {}


def test_empty_needs_enough_logged_counts():
    assert issues(log("a", 24, lambda i: parsed("a", 0) if i > 140 else None)) == {}


def test_stale_without_new_homes():
    lines = log("a", 240, lambda i: parsed("a", 5, new=1 if i == 0 else 0))
    issue = issues(lines)["a"]
    assert (issue["problem"], issue["homes_last_run"]) == ("stale", 5)
    assert issue["last_new_home"] == "2026-06-10 12:10:00"
    assert issues(lines, {"a": {"max_days_without_new": 31}}) == {}


def test_not_stale_with_recent_or_too_little_history():
    assert issues(log("a", 240, lambda i: parsed("a", 5, new=1 if i == 1000 else 0))) == {}
    assert issues(log("a", 120, lambda i: parsed("a", 5))) == {}


def test_stale_ignores_time_without_runs():
    lines = log("a", 480, lambda i: parsed("a", 5, new=1), start=470) + log("a", 24, lambda i: parsed("a", 5))
    assert issues(lines) == {}


def test_best_effort_only_needs_an_occasional_success():
    config = {"a": {"mode": "best_effort", "max_days_without_success": 3}}
    rare = log("a", 120, lambda i: parsed("a", 5) if i % 200 == 199 else error("a"))
    assert issues(rare, config) == {}
    assert issues(log("a", 120, lambda i: error("a")), config)["a"]["problem"] == "no_success"
    # Getting through without finding anything is not a success
    empty = log("a", 120, lambda i: parsed("a", 0) if i % 200 == 199 else error("a"))
    assert issues(empty, config)["a"]["problem"] == "no_success"


def test_best_effort_ignores_time_without_runs():
    config = {"a": {"mode": "best_effort", "max_days_without_success": 3}}
    lines = log("a", 900, lambda i: parsed("a", 5), start=890) + log("a", 5, lambda i: error("a"))
    assert issues(lines, config) == {}


def test_stopped_unless_disabled():
    lines = log("a", 48, lambda i: parsed("a", 5), start=6) + log("b", 48, lambda i: parsed("b", 5))
    assert issues(lines)["a"]["problem"] == "stopped"
    lines.append("2026-06-20 11:55:00,000 [WARNING] [a]: No (enabled) targets in database")
    assert issues(lines) == {}


def test_skipped_runs_do_not_count():
    skip = log("a", 24, lambda i: ("[INFO]", "a skip: next-run gate not reached"))
    assert issues(log("a", 72, lambda i: parsed("a", 5), start=24) + skip)["a"]["problem"] == "stopped"


def test_stale_log_is_reported_instead_of_every_scraper():
    report = check(log("a", 48, lambda i: parsed("a", 5), start=3), {}, NOW)
    assert report["log_stale"] and report["issues"] == {}



def daytime(agency, days, result=lambda: parsed("x", 5)):
    """Runs every 10 minutes from 06:00 until 22:50 on each of `days` (dates of June 2026)."""
    lines = []
    for day in days:
        for i in range(17 * 6):
            time = (datetime(2026, 6, day, 6, 0) + timedelta(minutes=10 * i)).strftime("%Y-%m-%d %H:%M:%S")
            level, message = result()
            lines.append(f"{time},000 {level} [{agency}]: {message.replace('[x ', f'[{agency} ')}")
            lines.append(f"{time},500 [INFO] [{agency}]: Scrape took 1.00 seconds")
    return lines


def at(lines, now):
    """Issues at `now`, with another scraper that runs all the time so the log is not stale."""
    other = []
    for i in range(1, 3 * 24 * 6 + 1):
        time = (now - timedelta(minutes=10 * i)).strftime("%Y-%m-%d %H:%M:%S")
        other += [f"{time},000 [INFO] [b]: [b (8)] Parsed 5 homes, 0 new", f"{time},500 [INFO] [b]: Scrape took 1.00 seconds"]
    return check(sorted(lines + other), {}, now)["issues"]


def test_daytime_schedule_is_not_stopped_at_night():
    assert at(daytime("a", [18, 19]), datetime(2026, 6, 20, 3, 0)) == {}


def test_stopped_when_it_ran_at_this_time_yesterday():
    always = log("a", 48, lambda i: parsed("a", 5))   # until NOW, 2026-06-20 12:00
    stopped_at_23 = [line for line in always if line < "2026-06-19 23"]
    assert at(stopped_at_23, datetime(2026, 6, 20, 3, 0))["a"]["problem"] == "stopped"


def test_daytime_schedule_is_stopped_after_a_day_without_runs():
    assert at(daytime("a", [17, 18]), datetime(2026, 6, 20, 3, 0))["a"]["problem"] == "stopped"


def test_daytime_schedule_is_still_checked_at_night():
    failing = daytime("a", [18, 19], lambda: ("[ERROR]", "[x (7)] ConnectionError('Got a non-OK status code: 403')"))
    assert at(failing, datetime(2026, 6, 20, 3, 0))["a"]["problem"] == "down"
