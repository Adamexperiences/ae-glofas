"""Re-labels the seasonal outlook so that week 1 always means the next 7 days.

Copernicus issues the seasonal forecast once a month, starting on the 1st. data/outlook.json
keeps every forecast week with its real calendar date; this script turns that into the
"weeks from today" lists in glofas.json that the website reads. Standard library only.
"""
import datetime, json, math, os

OUTLOOK = "data/outlook.json"
FEED = "glofas.json"
RATINGS = "data/ratings.json"
HORIZON_WEEKS = 8
MIN_WEEKS = 9   # the website needs weeks 1 to 9


def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default


def level(flow, r):
    if not r or flow is None:
        return None
    if r.get("method") == "loglin":
        return round(r["a"] * math.log(max(flow, 1.0)) + r["b"], 1)
    return None


def redate(rec, src, rating, today):
    """Update one gauge record in place. Returns False (record untouched) if the forecast is too old."""
    weeks, months = [], {}
    for w in src["weeks"]:
        d = datetime.date.fromisoformat(w["date"])
        ahead = (d - today).days
        if ahead <= 0:
            continue
        n = math.ceil(ahead / 7)
        weeks.append({"week": n, "horizon_days": n * 7, **w})
        months.setdefault((d.year, d.month), []).append(w["as_planned"])
    if len(weeks) < MIN_WEEKS or weeks[0]["week"] != 1:
        return False
    rec["weekly"] = weeks
    rec["monthly"] = [{"month": m, "as_planned": round(sum(v) / len(v), 3), "source": "forecast"}
                      for (_, m), v in sorted(months.items())[:8]]
    rec["current_flow"] = weeks[0]["med_flow"]
    rec["forecast_start"] = src["start"]
    rec["labelled_day"] = today.isoformat()
    if rating:
        rec["heights_cm"] = [{"horizon_days": w["horizon_days"], "level_cm": level(w["med_flow"], rating),
                              "predicted": w["horizon_days"] > 14} for w in weeks if w["week"] <= HORIZON_WEEKS]
        rec["rating"] = rating.get("method")
    return True


def main(today=None):
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    feed, outlook, ratings = load(FEED, {}), load(OUTLOOK, {}), load(RATINGS, {})
    stale = []
    for name, src in outlook.items():
        rec = feed.get("gauges", {}).get(name)
        if rec is None or not redate(rec, src, ratings.get(name), today):
            stale.append(name)
    json.dump(feed, open(FEED, "w"))
    print("re-labelled", len(outlook) - len(stale), "gauges for", today, "| not updated:", stale or "none")
    if stale:
        raise SystemExit("forecast missing or too old for: " + ", ".join(stale))


if __name__ == "__main__":
    main()
