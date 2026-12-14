"""Build data.json from Health Canada shortage + discontinuation CSV exports.
Usage: python3 -I build_data.py <shortage_csv> <discontinuation_csv>"""
import csv, json, sys, statistics as st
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

    act = defaultdict(list)
    for r in rows:
        if r["Shortage status"] == "Actual shortage":
            name = (r["Common or Proper name"].strip() or r["Ingredients"].strip()).upper() or "UNKNOWN"
            act[name].append(r)
    active = []
    for name, v in act.items():
        starts = [r["_a"] for r in v if r["_a"]]
        active.append({"name": name, "products": len(v),
                       "companies": len({r["Company Name"].strip().upper() for r in v}),
                       "since": min(starts).isoformat() if starts else None,
                       "reason": Counter(r["_reason"] for r in v).most_common(1)[0][0]})
    active.sort(key=lambda x: (-x["products"], x["name"]))

    out = {"as_of": as_of.isoformat(),
           "kpis": {"total_reports": n, "reports_since_2017": sum(years.values()),
                    "active": status["Actual shortage"], "anticipated": status["Anticipated shortage"],
                    "avoided": status["Avoided shortage"], "median_days": med(days),
                    "pct_manufacturing": round(100 * reasons["Manufacturing disruption"] / n, 1),
                    "tier3_active": sum(r["Tier 3"] == "Yes" and r["Shortage status"] == "Actual shortage" for r in rows),
                    "discontinuations_total": len(disc)},
           "by_year": by_year,
           "reasons": [{"label": k, "count": c} for k, c in reasons.most_common()],
           "atc": atc, "duration_buckets": buckets, "active": active}

    # self-checks
    assert sum(reasons.values()) == n
    assert sum(b["count"] for b in buckets) == len(days)
    assert sum(a["count"] for a in atc) == n
    assert sum(p["products"] for p in active) == status["Actual shortage"] == out["kpis"]["active"]
    assert all(x >= 0 for x in days) and len(days) > 0
    assert sum(status.values()) == n and by_year[-1]["partial"]
    assert [a["count"] for a in atc] == sorted((a["count"] for a in atc), reverse=True)

    p = Path(__file__).resolve().parent / "data.json"
    p.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"as_of {out['as_of']}  rows {n}  valid durations {len(days)}  active groups {len(active)}")
    print(out["kpis"])
    print(f"data.json {p.stat().st_size} bytes")
    assert p.stat().st_size < 150_000


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
