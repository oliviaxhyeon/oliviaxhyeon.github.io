"""Build data.json from Health Canada shortage + discontinuation CSV exports.
Usage: python3 -I build_data.py <shortage_csv> <discontinuation_csv>"""
import csv, json, re, sys, statistics as st
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REASONS = {
    "Disruption of the manufacture of the drug.": "Manufacturing disruption",
    "Demand increase for the drug.": "Demand increase",
    "Delay in shipping of the drug.": "Shipping delay",
    "Other (Please describe in comments)": "Other",
    "Requirements related to complying with good manufacturing practices.": "GMP compliance",
    "Shortage of an active ingredient.": "Active ingredient shortage",
    "Shortage of an inactive ingredient or component.": "Inactive ingredient/component shortage",
}
ATC = {"A": "Alimentary tract & metabolism", "B": "Blood", "C": "Cardiovascular",
       "D": "Dermatologicals", "G": "Genito-urinary & sex hormones", "H": "Systemic hormones",
       "J": "Anti-infectives", "L": "Cancer & immune", "M": "Musculo-skeletal",
       "N": "Nervous system", "P": "Antiparasitic", "R": "Respiratory", "S": "Sensory organs",
       "V": "Various"}
BUCKETS = [("Under 2 weeks", 0, 14), ("2–4 weeks", 14, 28), ("1–3 months", 28, 91),
           ("3–6 months", 91, 182), ("6–12 months", 182, 365), ("Over 1 year", 365, 10**9)]
DISC_REASONS = {"Other (Please describe in comments)": "Other"}
LAG_BUCKETS = [("Over 30 days before", -10**9, -30), ("1–30 days before", -30, 0), ("0–5 days after", 0, 6),
               ("6–30 days after", 6, 31), ("Over 30 days after", 31, 10**9)]  # [lo, hi) on lag = created - start
ATC_COL = "Anatomical Therapeutical Chemical (ATC) Code"


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        f.readline()  # title/disclaimer row
        return list(csv.DictReader(f))


def d(s):
    try:
        return date.fromisoformat((s or "").strip())
    except ValueError:
        return None


def tc(s):  # title-case a company name; only letter case changes
    s = re.sub(r"'S\b", "'s", s.strip().title())
    return re.sub(r"\b(Ulc|Llc|Lp|Usa|Uk)\b", lambda m: m.group(1).upper(), s)


def med(xs):
    return round(st.median(xs)) if xs else None


def main(sp, dp):
    rows, disc = read(sp), read(dp)
    for r in rows:
        r["_a"], r["_z"] = d(r["Actual start date"]), d(r["Actual end date"])
        r["_days"] = (r["_z"] - r["_a"]).days if r["_a"] and r["_z"] else None
        if r["_days"] is not None and r["_days"] < 0:
            r["_days"] = None  # bad data
        r["_reason"] = REASONS.get(r["Reason"].strip(), "Other")
    n = len(rows)
    as_of = max(x for x in (d(r["Date Updated"]) for r in rows) if x)
    status = Counter(r["Shortage status"] for r in rows)
    days = [r["_days"] for r in rows if r["_days"] is not None]
    reasons = Counter(r["_reason"] for r in rows)

    years = Counter()
    for r in rows:
        s = r["_a"] or d(r["Anticipated start date"])
        if s and 2017 <= s.year <= as_of.year:
            years[s.year] += 1
    by_year = [{"year": y, "count": years[y], "partial": y == as_of.year}
               for y in range(2017, as_of.year + 1)]

    grp = defaultdict(list)
    for r in rows:
        c = r[ATC_COL].strip()[:1].upper()
        grp[ATC[c] if c in ATC else "Unclassified"].append(r)
    atc = sorted(({"name": k, "count": len(v), "median_days": med([r["_days"] for r in v if r["_days"] is not None])}
                  for k, v in grp.items()), key=lambda x: (-x["count"], x["name"]))

    buckets = [{"label": l, "count": sum(lo <= x < hi for x in days)} for l, lo, hi in BUCKETS]

    out = {"as_of": as_of.isoformat(),
           "kpis": {"total_reports": n, "reports_since_2017": sum(years.values()),
                    "active": status["Actual shortage"], "anticipated": status["Anticipated shortage"],
                    "avoided": status["Avoided shortage"], "median_days": med(days),
                    "pct_manufacturing": round(100 * reasons["Manufacturing disruption"] / n, 1),
                    "discontinuations_total": len(disc)},
           "by_year": by_year,
           "reasons": [{"label": k, "count": c} for k, c in reasons.most_common()],
           "atc": atc, "duration_buckets": buckets}


    # --- reasons: add median duration
    reason_days = defaultdict(list)
    for r in rows:
        if r["_days"] is not None:
            reason_days[r["_reason"]].append(r["_days"])
    for x in out["reasons"]:
        x["median_days"] = med(reason_days[x["label"]])

    # --- backlog: reports in actual shortage on each month-end (last point = as_of)
    def eom(y, m):
        return date(y + (m == 12), m % 12 + 1, 1).toordinal() - 1
    backlog, y, m = [], 2017, 3
    while (y, m) <= (as_of.year, as_of.month):
        day = date.fromordinal(eom(y, m)) if (y, m) != (as_of.year, as_of.month) else as_of
        c = sum(1 for r in rows if r["_a"] and r["_a"] <= day and
                ((r["_z"] and r["_z"] > day) or (not r["_z"] and r["Shortage status"] == "Actual shortage")))
        backlog.append({"m": f"{y}-{m:02d}", "n": c})
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    out["backlog"] = backlog

    # --- route
    rg = defaultdict(list)
    for r in rows:
        tok = r["Route of administration"].split(";")[0].strip().upper()
        rg[tok or "UNKNOWN"].append(r)
    routes = sorted(({"name": k.title(), "count": len(v), "median_days": med([r["_days"] for r in v if r["_days"] is not None])}
                     for k, v in rg.items()), key=lambda x: (-x["count"], x["name"]))
    assert sum(len(v) for v in rg.values()) == n
    out["routes"] = routes[:8]

    # --- chronic: distinct start months per drug name
    cg = defaultdict(list)
    for r in rows:
        nm = r["Common or Proper name"].strip()
        if nm:
            cg[nm.upper()].append(r)
    chron = []
    for k, v in cg.items():
        ds = [r["_a"] or d(r["Anticipated start date"]) for r in v]
        ds = [x for x in ds if x and 2017 <= x.year <= as_of.year]  # same window as the year chart
        if ds:
            chron.append({"name": Counter(r["Common or Proper name"].strip() for r in v).most_common(1)[0][0],
                          "months": len({(x.year, x.month) for x in ds}), "reports": len(v),
                          "first": min(ds).year, "last": max(ds).year})
    chron.sort(key=lambda x: (-x["months"], -x["reports"], x["name"]))
    out["chronic"] = chron[:15]

    # --- companies
    cc = Counter(r["Company Name"].strip().upper() for r in rows)
    assert "" not in cc and sum(cc.values()) == n
    top10 = cc.most_common(10)
    out["companies"] = {"distinct": len(cc), "top10_share": round(100 * sum(c for _, c in top10) / n, 1),
                        "top": [{"name": tc(k), "count": c, "share": round(100 * c / n, 1)} for k, c in top10]}

    # --- timeliness
    lags = [(d(r["Date Created"]) - r["_a"]).days for r in rows if r["_a"] and d(r["Date Created"])]
    lb = [{"label": l, "count": sum(lo <= x < hi for x in lags)} for l, lo, hi in LAG_BUCKETS]
    out["timeliness"] = {"n": len(lags), "buckets": lb,
                         "pct_before": round(100 * sum(x < 0 for x in lags) / len(lags), 1),
                         "pct_late": round(100 * sum(x > 5 for x in lags) / len(lags), 1),
                         "median_lag": med(lags)}

    # --- discontinuations
    dyears, dreasons = Counter(), Counter()
    for r in disc:
        dt = d(r["Discontinuation date"]) or d(r["Anticipated discontinuation date"])
        if dt and 2017 <= dt.year <= as_of.year:
            dyears[dt.year] += 1
        rs = r["Reason"].strip()
        dreasons[DISC_REASONS.get(rs, rs) or "Other"] += 1
    out["disc"] = {"total": len(disc),
                   "by_year": [{"year": yy, "count": dyears[yy], "partial": yy == as_of.year} for yy in range(2017, as_of.year + 1)],
                   "reasons": [{"label": k, "count": c} for k, c in dreasons.most_common()]}

    # self-checks (new)
    assert sum(x["count"] for x in out["reasons"]) == n and all(x["median_days"] is not None for x in out["reasons"])
    assert len(backlog) == (as_of.year - 2017) * 12 + as_of.month - 2 and all(b["n"] >= 0 for b in backlog)
    assert backlog[-1]["n"] <= max(b["n"] for b in backlog) and backlog[-1]["m"] == as_of.isoformat()[:7]
    assert backlog[-1]["n"] >= status["Actual shortage"] - sum(1 for r in rows if r["Shortage status"] == "Actual shortage" and not r["_a"]) - sum(1 for r in rows if r["Shortage status"] == "Actual shortage" and r["_z"])
    assert len(out["routes"]) == 8 and all(x["count"] > 0 for x in out["routes"]) and sum(x["count"] for x in out["routes"]) <= n
    assert [x["count"] for x in out["routes"]] == sorted((x["count"] for x in out["routes"]), reverse=True)
    assert len(chron) > 15 and all(0 < c["months"] <= c["reports"] and c["first"] <= c["last"] for c in out["chronic"])
    assert [c["months"] for c in out["chronic"]] == sorted((c["months"] for c in out["chronic"]), reverse=True)
    assert sum(c["count"] for c in out["companies"]["top"]) <= n and out["companies"]["distinct"] >= 10
    assert 0 < out["companies"]["top10_share"] <= 100
    assert sum(b["count"] for b in lb) == len(lags) and len(lags) > 0 and all(b["count"] >= 0 for b in lb)
    assert abs(out["timeliness"]["pct_before"] - 100 * (lb[0]["count"] + lb[1]["count"]) / len(lags)) < 0.06
    assert abs(out["timeliness"]["pct_late"] - 100 * (lb[3]["count"] + lb[4]["count"]) / len(lags)) < 0.06
    assert sum(x["count"] for x in out["disc"]["reasons"]) == len(disc)
    assert sum(x["count"] for x in out["disc"]["by_year"]) <= len(disc) and all(x["count"] >= 0 for x in out["disc"]["by_year"])

    # self-checks
    assert sum(reasons.values()) == n
    assert sum(b["count"] for b in buckets) == len(days)
    assert sum(a["count"] for a in atc) == n
    assert out["kpis"]["active"] == status["Actual shortage"]
    assert all(x >= 0 for x in days) and len(days) > 0
    assert sum(status.values()) == n and by_year[-1]["partial"]
    assert [a["count"] for a in atc] == sorted((a["count"] for a in atc), reverse=True)

    p = Path(__file__).resolve().parent / "data.json"
    p.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"as_of {out['as_of']}  rows {n}  valid durations {len(days)}")
    print(out["kpis"])
    print("backlog first/peak/last", backlog[0], max(backlog, key=lambda b: b["n"]), backlog[-1])
    print("reasons", out["reasons"]); print("routes", out["routes"]); print("chronic", out["chronic"][:5])
    print("companies", out["companies"]["distinct"], out["companies"]["top10_share"], out["companies"]["top"][:3])
    print("timeliness", out["timeliness"]); print("disc", out["disc"])
    print(f"data.json {p.stat().st_size} bytes")
    assert p.stat().st_size < 250_000


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
