import json
import logging
import hashlib
import os
import traceback
import requests
from time import sleep
from asyncio import run
from collections import Counter
from functools import lru_cache
from telegram.error import Forbidden
from datetime import datetime, timedelta, timezone

try:
    from hestia_utils.pararius_scraper import scrape_pararius
    # This is not open source: Pararius was very quick to fix the last workaround for their
    # anti-scrape measures, I kinda suspect them of watching the Hestia repo... Good luck!
    HAS_PARARIUS_SCRAPER = True
except ImportError:
    HAS_PARARIUS_SCRAPER = False

try:
    from hestia_utils.ikwilhuren_scraper import scrape_ikwilhuren
    HAS_IKWILHUREN_SCRAPER = True
except ImportError:
    HAS_IKWILHUREN_SCRAPER = False

try:
    from hestia_utils.athome_scraper import scrape_athome
    HAS_ATHOME_SCRAPER = True
except ImportError:
    HAS_ATHOME_SCRAPER = False

try:
    from hestia_utils.funda_scraper import scrape_funda
    HAS_FUNDA_SCRAPER = True
except ImportError:
    HAS_FUNDA_SCRAPER = False

import hestia_utils.db as db
import hestia_utils.meta as meta
import hestia_utils.secrets as secrets
import hestia_utils.apns as apns
import hestia_utils.strings as strings
from hestia_utils.parser import Home, HomeResults

HESTIA_TARGET = os.environ.get("HESTIA_TARGET", "")

logger = logging.getLogger(HESTIA_TARGET or "maintenance")
logger.setLevel(logging.INFO)

APNS_MAX_RETRIES = 3
APNS_RETRY_BASE_SECONDS = 0.5
APNS_INVALID_TOKEN_THRESHOLD = 1
SCRAPER_METRICS = Counter()


def _increment_scraper_metric(metric_name: str, outcome: str) -> int:
    key = f"{metric_name}:{outcome}"
    SCRAPER_METRICS[key] += 1
    value = SCRAPER_METRICS[key]
    logger.debug("scraper_metric metric=%s outcome=%s value=%s", metric_name, outcome, value)
    return value


def _build_error_fingerprint(component: str, target: dict, exc: BaseException) -> str:
    raw = "|".join(
        [
            component,
            str(target.get("id", -1)),
            str(target.get("agency", "unknown")),
            exc.__class__.__name__,
            str(exc),
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _build_daily_error_digest() -> str:
    rows = db.get_recent_error_rollups(hours=24, limit=20)
    if not rows:
        return ""

    message = "\n\nError digest (past 24h):"
    for row in rows:
        message += (
            f"\n- {row['total_count']}x {row['error_class']}"
            f" [{row['agency']}:{row['target_id']}]"
            f" ({row['component']})"
        )
        short_message = str(row["message"]).replace("\n", " ").strip()
        if short_message:
            message += f"\n  {short_message[:160]}"

    return message


def _build_zero_results_digest() -> str:
    rows = db.get_enabled_targets_without_recent_homes(default_days=7)
    if not rows:
        return ""

    message = "\n\nEnabled targets with 0 listings within their alert window:"
    for row in rows:
        message += f"\n- {row['agency']} ({row['id']}): 0 in past {row['threshold_days']} days"
    return message


async def _record_target_error(target: dict, exc: BaseException) -> None:
    try:
        db.upsert_error_rollup(
            fingerprint=_build_error_fingerprint("scrape_site", target, exc),
            component="scrape_site",
            agency=str(target.get("agency", "unknown")),
            target_id=int(target.get("id", 0)),
            error_class=exc.__class__.__name__,
            message=str(exc)[:400],
            sample="".join(traceback.format_exception_only(type(exc), exc)).strip()[:1000],
            context={"method": target.get("method"), "queryurl": target.get("queryurl")},
        )
    except BaseException as db_error:
        fallback_error = f"Failed to persist error rollup for target {target.get('id')}: {repr(db_error)}"
        logger.error(fallback_error)
        await meta.BOT.send_message(text=fallback_error, chat_id=secrets.OWN_CHAT_ID)


@lru_cache(1)
def _get_agency_pretty_name() -> str:
    agency = db.fetch_one("SELECT agency, user_info FROM hestia.targets WHERE agency = %s", [HESTIA_TARGET,])
    return agency.get("user_info", {}).get("agency", HESTIA_TARGET)


async def main() -> None:

    # Maintenance tasks — only run when HESTIA_TARGET is not set
    if not HESTIA_TARGET:
        # Once a day at exactly 19:00 UTC, check some stuff and send an alert if necessary
        if datetime.now().hour == 19 and datetime.now().minute < 5:
            message = ""
            if db.get_dev_mode():
                message += "\n\nDev mode is enabled"
            if db.get_scraper_halted() and 'dev' not in meta.APP_VERSION:
                message += "\n\nScraper is halted"

            # Check if the donation link is expiring soon
            # Expiry of Tikkie links is 14 days, start warning after 13
            last_updated = db.get_donation_link_updated()
            if datetime.now() - last_updated >= timedelta(days=13):
                message += "\n\nDonation link expiring soon, use /setdonate"

            message += _build_daily_error_digest()
            message += _build_zero_results_digest()
            db.cleanup_error_rollups(retention_days=30)

            if message:
                await meta.BOT.send_message(text=message[2:], chat_id=secrets.OWN_CHAT_ID)

        # Once a week, Friday 6pm UTC, send all who subscribed three weeks ago a thanks with a donation link reminder
        if datetime.now().weekday() == 4 and datetime.now().hour == 18 and datetime.now().minute < 4:
            if db.get_dev_mode():
                logger.warning("Dev mode is enabled, not broadcasting thanks messages")
            else:
                subs = db.fetch_all("""
                    SELECT * FROM hestia.subscribers
                    WHERE telegram_enabled = true
                    AND date_added BETWEEN NOW() - INTERVAL '4 weeks' AND NOW() - INTERVAL '3 weeks'
                """)

                donation_link = db.get_donation_link()
                logger.info(f"Broadcasting thanks message to {len(subs)} subscribers")
                for sub in subs:
                    sleep(1/29)  # avoid rate limit (broadcasting to max 30 users per second)
                    message = strings.get("weekly_reminder", int(sub["telegram_id"]), [donation_link])
                    try:
                        await meta.BOT.send_message(text=message, chat_id=sub["telegram_id"], parse_mode="MarkdownV2", disable_web_page_preview=True)
                    except BaseException as e:
                        logger.warning(f"Exception while broadcasting thanks message to {sub['telegram_id']}: {repr(e)}")
                        continue

        return  # maintenance container does not scrape

    # Scraping — only run when HESTIA_TARGET is set
    if not db.get_scraper_halted():
        scrape_start_ts = datetime.now()
        targets = db.fetch_all(
            "SELECT * FROM hestia.targets WHERE enabled = true AND agency = %s",
            [HESTIA_TARGET,]
        )
        if targets:
            for target in targets:
                try:
                    await scrape_site(target)
                except BaseException as e:
                    error = f"[{target['agency']} ({target['id']})] {repr(e)}"
                    logger.error(error)
                    await _record_target_error(target, e)
            scrape_duration = datetime.now() - scrape_start_ts
            logger.info(f"Scrape took {scrape_duration.total_seconds():.2f} seconds")
        else:
            logger.warning("No (enabled) targets in database")
    else:
        logger.warning("Scraper is halted")


async def broadcast(homes: list[Home]) -> None:
    subs = set()
    apns_client = apns.APNsClient()
    apns_invalid_counts: dict[int, int] = {}
    
    if db.get_dev_mode():
        subs = db.fetch_all(
            "SELECT * FROM hestia.subscribers WHERE (telegram_enabled = true OR apns_token IS NOT NULL) AND user_level > 1"
        )
    else:
        subs = db.fetch_all("SELECT * FROM hestia.subscribers WHERE telegram_enabled = true OR apns_token IS NOT NULL")
    
    for home in homes:
        for sub in subs:
            # Apply filters
            price_ok = (home.price >= sub["filter_min_price"] and home.price <= sub["filter_max_price"])
            sqm_ok = (sub["filter_min_sqm"] == 0) or (home.sqm == -1) or (home.sqm >= sub["filter_min_sqm"])
            if price_ok and sqm_ok and home.city.lower() in sub["filter_cities"] and home.agency in sub["filter_agencies"]:
                display_address = apns.DEDUP_SUFFIX_RE.sub("", home.address)
                message = f"{meta.HOUSE_EMOJI} {display_address}, {home.city}\n"
                message += f"{meta.EURO_EMOJI} €{home.price}/m\n"
                if home.sqm > 0:
                    message += f"{meta.SQM_EMOJI} {home.sqm} m\u00b2\n"
                message += "\n"
                message = meta.escape_markdownv2(message)
                agency_name = meta.escape_markdownv2(_get_agency_pretty_name())
                home_url = meta.escape_markdownv2_url(home.url)
                message += f"{meta.LINK_EMOJI} [{agency_name}]({home_url})"

                if sub.get("telegram_enabled") and sub.get("telegram_id"):
                    try:
                        await meta.BOT.send_message(text=message, chat_id=sub["telegram_id"], parse_mode="MarkdownV2")
                    except Forbidden as e:
                        # This means the user deleted their account or blocked the bot, so disable them
                        db.disable_user(sub["telegram_id"])
                        logger.info(
                            f"Removed subscriber with Telegram id {str(sub['telegram_id'])} due to broadcast failure: {repr(e)}"
                        )
                    except Exception as e:
                        # Log any other exceptions
                        logger.warning(f"Failed to broadcast to {sub['telegram_id']}: {repr(e)}")

                apns_token = sub.get("apns_token")
                if not apns_token or not apns_client.enabled:
                    continue

                payload = apns.build_home_notification_payload(home, agency_name)
                result = None
                for attempt in range(1, APNS_MAX_RETRIES + 1):
                    result = apns_client.send(apns_token, payload)
                    if result.ok:
                        _increment_scraper_metric("apns", "success")
                        logger.debug(
                            "APNs send success subscriber_id=%s device_id=%s",
                            str(sub.get("id")),
                            str(sub.get("device_id")),
                        )
                        break
                    if not result.should_retry or attempt == APNS_MAX_RETRIES:
                        break
                    backoff_seconds = APNS_RETRY_BASE_SECONDS * (2 ** (attempt - 1))
                    sleep(backoff_seconds)

                if result is None or result.ok:
                    continue

                logger.warning(
                    "APNs send failure subscriber_id=%s device_id=%s status=%s reason=%s retryable=%s",
                    str(sub.get("id")),
                    str(sub.get("device_id")),
                    str(result.status_code),
                    result.reason,
                    str(result.should_retry),
                )
                _increment_scraper_metric("apns", "failure")

                if result.permanent_invalid and sub.get("id") is not None:
                    sub_id = int(sub["id"])
                    apns_invalid_counts[sub_id] = apns_invalid_counts.get(sub_id, 0) + 1
                    if apns_invalid_counts[sub_id] >= APNS_INVALID_TOKEN_THRESHOLD:
                        db.clear_apns_token(sub_id)
                        logger.info(
                            "Cleared APNs token for subscriber_id=%s after invalid token failures=%s",
                            str(sub_id),
                            str(apns_invalid_counts[sub_id]),
                        )


def _log_parsed_homes(target: dict, homes: list[Home], new_homes: list[Home]) -> None:
    # A successful response with 0 homes is the only sign of some site changes, so always log the count
    logger.info(f"[{target['agency']} ({target['id']})] Parsed {len(homes)} homes, {len(new_homes)} new")


async def scrape_site(target: dict) -> None:
    if target["agency"] == "ikwilhuren":
        if not HAS_IKWILHUREN_SCRAPER:
            logger.warning("ikwilhuren scraper module not found, skipping")
            return
        new_homes = []
        prev_homes = [
            Home(home["address"], home["city"])
            for home in db.fetch_all("SELECT address, city FROM hestia.homes WHERE date_added > now() - interval '180 day'")
        ]
        homes = scrape_ikwilhuren(target)
        for home in homes:
            if home not in prev_homes:
                new_homes.append(home)
        _log_parsed_homes(target, homes, new_homes)
        for home in new_homes:
            db.add_home(home.url, home.address, home.city, home.price, home.agency, datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), home.sqm)
        await broadcast(new_homes)

    elif target["agency"] == "pararius":
        if not HAS_PARARIUS_SCRAPER:
            logger.warning("Pararius scraper module not found, skipping")
            return
        new_homes = []
        prev_homes = [
            Home(home["address"], home["city"])
            for home in db.fetch_all("SELECT address, city FROM hestia.homes WHERE date_added > now() - interval '180 day'")
        ]
        homes = scrape_pararius(target)
        for home in homes:
            if home not in prev_homes:
                new_homes.append(home)
        _log_parsed_homes(target, homes, new_homes)
        for home in new_homes:
            db.add_home(home.url, home.address, home.city, home.price, home.agency, datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), home.sqm)
        await broadcast(new_homes)

    elif target["agency"] == "funda":
        if not HAS_FUNDA_SCRAPER:
            logger.warning("Funda scraper module not found, skipping")
            return
        new_homes = []
        prev_homes = [
            Home(home["address"], home["city"])
            for home in db.fetch_all("SELECT address, city FROM hestia.homes WHERE date_added > now() - interval '180 day'")
        ]
        homes = scrape_funda(target)
        for home in homes:
            if home not in prev_homes:
                new_homes.append(home)
        _log_parsed_homes(target, homes, new_homes)
        for home in new_homes:
            db.add_home(home.url, home.address, home.city, home.price, home.agency, datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), home.sqm)
        await broadcast(new_homes)

    elif target["agency"] == "athome":
        if not HAS_ATHOME_SCRAPER:
            logger.warning("At Home scraper module not found, skipping")
            return
        new_homes = []
        prev_homes = [
            Home(home["address"], home["city"])
            for home in db.fetch_all("SELECT address, city FROM hestia.homes WHERE date_added > now() - interval '180 day'")
        ]
        homes = scrape_athome(target)
        for home in homes:
            if home not in prev_homes:
                new_homes.append(home)
        _log_parsed_homes(target, homes, new_homes)
        for home in new_homes:
            db.add_home(home.url, home.address, home.city, home.price, home.agency, datetime.now(timezone.utc).replace(tzinfo=None).isoformat(), home.sqm)
        await broadcast(new_homes)

    else:
        # Some sites cache responses per exact URL; {cachebust} makes every request unique
        queryurl = target["queryurl"].replace("{cachebust}", str(int(datetime.now().timestamp())))
        if target["method"] == "GET":
            r = requests.get(queryurl, headers=target["headers"])
        elif target["method"] == "POST":
            r = requests.post(queryurl, json=target["post_data"], headers=target["headers"])
        elif target["method"] == "POST_NDJSON":
            post_data = "\n".join(json.dumps(obj, separators=(",", ":")) for obj in target["post_data"]) + "\n"
            r = requests.post(queryurl, data=post_data, headers=target["headers"])
        else:
            raise ValueError(f"Unknown method {target['method']} for target id {target['id']}")
            
        if r.status_code == 200:
            prev_homes: list[Home] = []
            new_homes: list[Home] = []
            
            # Check retrieved homes against previously scraped homes (of the last 6 months)
            for home in db.fetch_all("SELECT address, city FROM hestia.homes WHERE date_added > now() - interval '180 day'"):
                prev_homes.append(Home(home["address"], home["city"]))
            homes = list(HomeResults(target["agency"], r))
            for home in homes:
                if home not in prev_homes:
                    new_homes.append(home)
            _log_parsed_homes(target, homes, new_homes)

            # Write new homes to database
            for home in new_homes:
                db.add_home(home.url,
                            home.address,
                            home.city,
                            home.price,
                            home.agency,
                            datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                            home.sqm)

            await broadcast(new_homes)
        else:
            raise ConnectionError(f"Got a non-OK status code: {r.status_code}")
    

if __name__ == '__main__':
    run(main())
