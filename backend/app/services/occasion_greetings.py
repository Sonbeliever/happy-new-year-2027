import logging
import json
import re
import threading
import time
from http.client import HTTPException
from datetime import date, datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from flask import current_app

from backend.app.services.gemini_wish_generator import GeminiGenerationError
from backend.app.services.gemini_wish_generator import generate_gemini_welcome


_LOGGER = logging.getLogger(__name__)
_CACHE_TTL_SECONDS = 12 * 60 * 60
_CACHE = {}
_CACHE_LOCK = threading.Lock()


def _cached_json(url, cache_key, timeout):
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _CACHE.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "HappyNewYear2027/1.0",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))

    with _CACHE_LOCK:
        _CACHE[cache_key] = (now + _CACHE_TTL_SECONDS, payload)
    return payload


def _occasion_name(raw_name, country_code):
    normalized = re.sub(
        r"[^a-z0-9]+",
        " ",
        raw_name.casefold().replace("'s", ""),
    ).strip()
    if "new year" in normalized:
        return "New Year's Day"
    if "eid al fitr" in normalized or "eid ul fitr" in normalized:
        return "Eid al-Fitr"
    if "eid al adha" in normalized or "eid ul adha" in normalized:
        return "Eid al-Adha"
    if "christmas" in normalized:
        return "Christmas"
    if "valentine" in normalized:
        return "Valentine's Day"
    if "mother" in normalized and "day" in normalized:
        return "Mother's Day"
    if "father" in normalized and "day" in normalized:
        return "Father's Day"
    if "women" in normalized and "day" in normalized:
        return "International Women's Day"
    if "national day" in normalized or "independence" in normalized:
        return "Nigeria Independence Day" if country_code == "NG" else raw_name
    if "democracy day" in normalized and country_code == "NG":
        return "Nigeria Democracy Day"
    return raw_name


def _holiday_candidates(day, country_code, api_url):
    if not api_url:
        return []
    url = api_url.format(year=day.year, country=quote(country_code))
    payload = _cached_json(url, ("holidays", url), timeout=2.5)
    if not isinstance(payload, list):
        raise ValueError("Holiday provider returned an invalid response")

    candidates = []
    for holiday in payload:
        if not isinstance(holiday, dict) or holiday.get("date") != day.isoformat():
            continue
        raw_name = holiday.get("localName") or holiday.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            continue
        types = holiday.get("types", [])
        if types and not any(item in {"Public", "School", "Observance"} for item in types):
            continue
        candidates.append({
            "name": _occasion_name(raw_name, country_code),
            "source": "public-holiday-calendar",
        })
    return candidates


def _hijri_candidate(day, country_code, api_url):
    if not api_url:
        return []
    day_path = day.strftime("%d-%m-%Y")
    url = api_url.format(date=quote(day_path), country=quote(country_code))
    payload = _cached_json(url, ("hijri", url), timeout=2.5)
    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise ValueError("Hijri calendar provider returned an unsuccessful response")
    data = payload.get("data") if isinstance(payload, dict) else None
    hijri = data.get("hijri") if isinstance(data, dict) else None
    if not isinstance(hijri, dict):
        raise ValueError("Hijri calendar provider returned an invalid response")
    try:
        hijri_day = int(hijri["day"])
        hijri_month = int(hijri["month"]["number"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Hijri calendar provider returned an invalid date") from error

    if hijri_day == 1 and hijri_month == 10:
        return [{"name": "Eid al-Fitr", "source": "aladhan-hijri-calendar"}]
    if hijri_day == 10 and hijri_month == 12:
        return [{"name": "Eid al-Adha", "source": "aladhan-hijri-calendar"}]
    return []


def _nth_weekday(year, month, weekday, occurrence):
    first = date(year, month, 1)
    days_until = (weekday - first.weekday()) % 7
    return date(year, month, 1 + days_until + 7 * (occurrence - 1))


def _easter_sunday(year):
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def _fallback_candidates(day, country_code):
    fixed = {
        (1, 1): "New Year's Day",
        (2, 14): "Valentine's Day",
        (3, 8): "International Women's Day",
        (10, 1): "Nigeria Independence Day",
        (12, 25): "Christmas",
    }
    candidates = []
    fixed_name = fixed.get((day.month, day.day))
    if fixed_name and (fixed_name != "Nigeria Independence Day" or country_code == "NG"):
        candidates.append({"name": fixed_name, "source": "maintained-fallback"})
    mothers_day = (
        _easter_sunday(day.year) - timedelta(days=21)
        if country_code == "NG"
        else _nth_weekday(day.year, 5, 6, 2)
    )
    if day == mothers_day:
        candidates.append({"name": "Mother's Day", "source": "maintained-fallback"})
    if day == _nth_weekday(day.year, 6, 6, 3):
        candidates.append({"name": "Father's Day", "source": "maintained-fallback"})
    return candidates


def _occasion_priority(name):
    priorities = {
        "Eid al-Fitr": 100,
        "Eid al-Adha": 100,
        "New Year's Day": 95,
        "Christmas": 95,
        "Nigeria Independence Day": 85,
        "Mother's Day": 80,
        "Father's Day": 80,
        "Valentine's Day": 75,
        "International Women's Day": 70,
        "Nigeria Democracy Day": 65,
    }
    return priorities.get(name, 50)


def _time_period(local_time):
    if 5 <= local_time.hour < 12:
        return "morning"
    if 12 <= local_time.hour < 17:
        return "afternoon"
    if 17 <= local_time.hour < 21:
        return "evening"
    return "night"


def _fallback_welcome(recipient_name, occasion, time_period):
    salutation = {
        "morning": f"Good morning, {recipient_name}!",
        "afternoon": f"Good afternoon, {recipient_name}!",
        "evening": f"Good evening, {recipient_name}!",
        "night": f"A peaceful night to you, {recipient_name}!",
    }[time_period]
    if not occasion:
        return (
            f"{salutation} It is another beautiful day, and I hope something "
            "wonderful happens to you. Someone has a special message waiting!"
        )
    if occasion == "New Year's Day":
        return (
            f"{salutation} Happy New Year 2027! May this fresh beginning bring "
            "you happiness, peace, success, and countless reasons to smile."
        )
    if occasion.startswith("Eid "):
        return (
            f"{salutation} Eid Mubarak! May this beautiful celebration bring "
            "peace, joy, and blessings to you and your loved ones."
        )
    if occasion == "Christmas":
        return (
            f"{salutation} Merry Christmas! May your day be filled with warmth, "
            "happiness, and beautiful moments with the people you love."
        )
    return (
        f"{salutation} Happy {occasion}! May this special day bring you joy, "
        "warm memories, and many reasons to feel celebrated."
    )


def build_welcome(recipient_name, sender_name, relationship, now=None):
    timezone_name = current_app.config.get("OCCASION_TIMEZONE", "Africa/Lagos")
    country_code = current_app.config.get("OCCASION_COUNTRY", "NG").upper()
    local_now = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(timezone_name))
    day = local_now.date()
    period = _time_period(local_now)
    candidates = _fallback_candidates(day, country_code)

    providers = (
        (
            "public holiday",
            lambda: _holiday_candidates(
                day,
                country_code,
                current_app.config.get("OCCASION_HOLIDAY_API_URL", ""),
            ),
        ),
        (
            "Hijri calendar",
            lambda: _hijri_candidate(
                day,
                country_code,
                current_app.config.get("OCCASION_HIJRI_API_URL", ""),
            ),
        ),
    )
    for provider_name, load_candidates in providers:
        try:
            candidates.extend(load_candidates())
        except (
            OSError,
            URLError,
            ValueError,
            TimeoutError,
            UnicodeDecodeError,
            HTTPException,
        ) as error:
            _LOGGER.warning(
                "%s lookup failed; using verified fallback data where available: %s",
                provider_name,
                error,
            )

    occasion = (
        max(candidates, key=lambda candidate: _occasion_priority(candidate["name"]))
        if candidates
        else None
    )
    occasion_name = occasion["name"] if occasion else None
    welcome = _fallback_welcome(recipient_name, occasion_name, period)
    api_key = current_app.config.get("GEMINI_API_KEY", "")
    if api_key:
        try:
            welcome = generate_gemini_welcome(
                recipient_name=recipient_name,
                sender_name=sender_name,
                relationship=relationship,
                occasion=occasion_name,
                local_date=day.isoformat(),
                local_time=local_now.strftime("%H:%M"),
                timezone_name=timezone_name,
                time_period=period,
                api_key=api_key,
                model=current_app.config.get("GEMINI_MODEL", "gemini-helium"),
                timeout=current_app.config.get("WELCOME_GEMINI_TIMEOUT_SECONDS", 4),
            )
        except GeminiGenerationError as error:
            _LOGGER.warning("Gemini welcome generation failed; using local greeting: %s", error)

    return {
        "message": welcome,
        "occasion": occasion_name,
        "occasion_source": occasion["source"] if occasion else None,
        "local_date": day.isoformat(),
        "local_time": local_now.strftime("%H:%M"),
        "timezone": timezone_name,
    }
