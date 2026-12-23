"""Bounded civil-date arithmetic. No holiday downloads or implicit date defaults."""
from datetime import date, timedelta

VERSION = "2026-12-23"
MAX_DAYS = 3660
ZONE = "Europe/London"
RULES = {
    "sdlt": (14, "tax_effective_date", "England", "HMRC, How to send an SDLT return",
             "https://www.gov.uk/guidance/how-to-send-a-stamp-duty-land-tax-return"),
    "ltt": (30, "tax_effective_date", "Wales", "LTTA 2017 s44 and WRA returns guidance",
            "https://www.gov.wales/land-transaction-tax-returns-and-payments-technical-guidance"),
    "mr01": (21, "company_charge_created", "England and Wales", "Companies House, Register a charge",
             "https://www.gov.uk/guidance/register-a-charge-mortgage-for-a-limited-company"),
    "priority": (30, "priority_search_receipt", "England and Wales", "HMLR PG12 section 5.2, LRR 2003 rule 131",
                 "https://www.gov.uk/government/publications/official-searches-and-outline-applications/"
                 "practice-guide-12-official-searches-and-outline-applications"),
}
ALIASES = {"os1": "priority", "os2": "priority", "hmrc-sdlt": "sdlt", "wra-ltt": "ltt", "company-charge": "mr01"}
CALENDAR_FIELDS = {"region", "version", "source", "verified_on", "from", "through", "holidays"}


def iso(value, label="date"):
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        except ValueError:
            pass
    raise ValueError(f"{label} must be YYYY-MM-DD")


def calendar_data(calendar):
    if calendar is None:
        return None, None, frozenset()
    if isinstance(calendar, dict):
        if set(calendar) != CALENDAR_FIELDS or any(
            not isinstance(calendar[k], str) or not calendar[k].strip()
            for k in CALENDAR_FIELDS - {"holidays"}
        ):
            raise ValueError("Supply calendar region, version, source, verified_on, from, through and holidays")
        if calendar["region"] != "england-and-wales":
            raise ValueError("Expected england-and-wales calendar")
        iso(calendar["verified_on"], "calendar verification")
        start, end = iso(calendar["from"]), iso(calendar["through"])
        if start > end:
            raise ValueError("Reversed calendar coverage")
        values = calendar["holidays"]
    else:
        start = end = None
        values = calendar
    if not isinstance(values, list) or len(values) > MAX_DAYS:
        raise ValueError("Expected a bounded holiday date list")
    dates = frozenset(iso(x, "holiday") for x in values)
    if len(dates) != len(values) or start and any(not start <= x <= end for x in dates):
        raise ValueError("Duplicate or out-of-window holiday")
    return start, end, dates


def count_days(start, days, *, direction=1, working=False, holidays=frozenset(), window=None):
    if type(days) is not int or not 0 <= days <= MAX_DAYS or direction not in (-1, 1):
        raise ValueError("Invalid day count or direction")
    current, accepted, trace = start, 0, []
    if window and not window[0] <= start <= window[1]:
        return None, trace
    while accepted < days:
        if len(trace) >= 2 * MAX_DAYS:
            return None, trace
        try:
            current += timedelta(days=direction)
        except OverflowError:
            return None, trace
        if window and not window[0] <= current <= window[1]:
            return None, trace
        reason = "counted"
        if working:
            if current.weekday() >= 5:
                reason = "weekend"
            elif current in holidays:
                reason = "holiday"
        accepted += int(reason == "counted")
        trace.append({"date": current.isoformat(), "reason": reason, "count": accepted})
    return current, trace


def offset(start, days, unit, calendar=None, direction=1):
    if type(days) is not int or not 0 <= days <= MAX_DAYS or direction not in (-1, 1):
        raise ValueError("Invalid day count or direction")
    working = unit in ("working_days", "business_days")
    if not working and unit != "calendar_days":
        raise ValueError("Unsupported counting unit")
    first, last, holidays = calendar_data(calendar if working else None)
    result = dict(due_date=None, unit=unit, period_days=days, first_day="exclusive_start",
                  direction="forward" if direction == 1 else "backward", adjustment="none",
                  timezone=ZONE, trace=[], reason=None, calendar=None)
    if working:
        result["adjustment"] = "exclude_weekends_and_listed_holidays"
        if calendar is None:
            result["reason"] = "calendar_missing"
            return result
        if first:
            result["calendar"] = {k: v for k, v in calendar.items() if k != "holidays"}
    end, result["trace"] = count_days(start, days, working=working, holidays=holidays,
                                      window=(first, last) if first else None, direction=direction)
    if end is None:
        result["reason"] = "calendar_exhausted" if first else "date_range_exhausted"
    elif working and not first:
        result.update(reason="calendar_coverage_unknown", illustrative_date=end.isoformat())
    else:
        result["due_date"] = end.isoformat()
    return result


def statutory(event, on, calendar=None):
    if not isinstance(event, str):
        raise ValueError("Invalid deadline rule")
    event = event.lower()
    key = ALIASES.get(event, event)
    if key not in RULES:
        raise ValueError("Unknown deadline rule. Check contractual provisions independently.")
    n, trigger, jurisdiction, source, url = RULES[key]
    priority = key == "priority"
    data = offset(iso(on, trigger), n, "working_days" if priority else "calendar_days", calendar)
    note = ("Provisional OS1/OS2 priority. Check actual receipt, certificate and interruptions. "
            "Expiry is at the end of the day. Target delivery by noon for day-list entry. "
            "The protected application must ultimately complete by registration." if priority else
            "Provisional ordinary period. Confirm the effective date and notifiability. "
            "Check payment cut-offs separately. No weekend rollover assumed.")
    if key == "mr01":
        note = "Provisional charge period from creation. Check entity, instrument, correct form and delivery."
    if data["reason"]:
        note += " Unresolved. Do not rely on any illustration. Check the complete calendar and date range."
    data.update(type=event, trigger=trigger, event_date=on, jurisdiction=jurisdiction, rule_version=VERSION,
                source=source, official_source=url, day_type="working" if priority else "calendar",
                warning=note, legal_status="UNRESOLVED" if data["reason"] else "PROVISIONAL CALCULATION",
                status="unresolved" if data["reason"] else "provisional_requires_case_check",
                delivery_by_noon_date=data["due_date"] if priority else None)
    return data
