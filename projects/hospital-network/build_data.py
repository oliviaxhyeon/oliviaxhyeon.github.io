"""Build data.json for the Ontario hospital supply network study.
Usage: python3 -I build_data.py <hospitals.geojson> <beds.xlsx>
Inputs: Ontario MOHSERLO service provider locations (geojson) and CIHI Hospital beds 2024-2025 (xlsx)."""
import difflib, itertools, json, math, re, statistics as st, sys, unicodedata
from datetime import date
from pathlib import Path

import openpyxl

CIRCUITY, KMH, TRUCK = 1.25, 75.0, 26
DEFAULTS = {"pallets": 0.1, "per_km": 3.0, "dc_fixed": 3.0e6}
FUZZ = 0.86
MAX_P = 5

# name, lat, lon
CANDIDATES = [
    ("Toronto", 43.6532, -79.3832), ("Mississauga", 43.5890, -79.6441), ("Brampton", 43.7315, -79.7624),
    ("Vaughan", 43.8361, -79.4983), ("Oshawa", 43.8971, -78.8658), ("Hamilton", 43.2557, -79.8711),
    ("Guelph", 43.5448, -80.2482), ("Kitchener", 43.4516, -80.4925), ("London", 42.9849, -81.2453),
    ("Windsor", 42.3149, -83.0364), ("Sarnia", 42.9745, -82.4066), ("Barrie", 44.3894, -79.6903),
    ("Orillia", 44.6082, -79.4197), ("Owen Sound", 44.5690, -80.9435), ("Peterborough", 44.3091, -78.3197),
    ("Belleville", 44.1628, -77.3832), ("Kingston", 44.2312, -76.4860), ("Cornwall", 45.0212, -74.7303),
    ("Ottawa", 45.4215, -75.6972), ("North Bay", 46.3091, -79.4608), ("Sudbury", 46.4917, -80.9930),
    ("Sault Ste. Marie", 46.5219, -84.3461), ("Timmins", 48.4758, -81.3305), ("Thunder Bay", 48.3809, -89.2477),
    ("Kenora", 49.7681, -94.4894),
]

# Sites with no year-round road access (all Weeneebayko Area Health Authority sites on the James Bay coast).
# Checked: every other site north of 50.5N (Sioux Lookout, Red Lake) is on the highway network.
FLY_IN_PARENT = "Weeneebayko Area Health Authority"

# Hand-pinned MOHSERLO site name -> CIHI row name, for pairs the generic matcher cannot see.
ALIASES = {
    "Hennick Bridgepoint Hospital": "Sinai Health System",
    "Brockville Mental Health Centre": "Royal Ottawa Health Care Group",
    "Casey House Hospice": "Casey House",
    # CIHI's McConnell Avenue row is in Cornwall (East Region): the former Hotel Dieu building
    "Hotel Dieu Hospital of Cornwall": "St. Joseph’s Continuing Care Centre — McConnell Avenue Site",
}

STOP = {"hospital", "hopital", "health", "centre", "center", "site", "inc", "the", "corporation"}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\[.*?\]", " ", s).replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s.replace("'", ""))
    return " ".join(w for w in s.split() if w not in STOP)


def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def num(v):
    if isinstance(v, (int, float)):
        return float(v)
    return None  # '— ', 'x', 'n/r', None -> none / not reported


def read_beds(path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["Table 1"]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [re.sub(r"\s+", " ", str(h or "")).strip() for h in rows[1]]
    ix = {h: i for i, h in enumerate(hdr)}
    tot_i, ac_i = ix["Total Hospital Beds‡"], ix["Total Acute Beds"]
    parts = [ix[k] for k in ("Total Acute Beds", "Mental Health and Substance Use", "Rehabilitation", "Long-Term Care")]
    out, checked = [], 0
    for r in rows[2:]:
        if str(r[0] or "").strip() != "Ontario":
            continue
        tot = num(r[tot_i])
        comp = [num(r[i]) for i in parts]
        if tot is not None and any(c is not None for c in comp) and all(c is not None or r[i] in ("— ", "—", None) for c, i in zip(comp, parts)):
            assert abs(tot - sum(c or 0 for c in comp)) < 1e-6, r[2]  # Total = acute + MH + rehab + LTC
            checked += 1
        raw = str(r[2]).replace("†", "").replace("‡", "").strip()
        out.append({"name": raw, "beds": tot, "aliases": {norm(p) for p in raw.split(" — ")} | {norm(re.sub(r"\[.*?\]", "", p)) for p in raw.split(" — ")}})
    print(f"CIHI Ontario rows: {len(out)}; {checked} rows verified Total = acute + MH&SU + rehab + LTC (NICU bassinets excluded)")
    return out


def main(gp, bp):
    gj = json.load(open(gp, encoding="utf-8"))
    sites = []
    for f in gj["features"]:
        p, (lon, lat) = f["properties"], f["geometry"]["coordinates"][:2]
        sites.append({"name": re.sub(r"\s+", " ", p["ENGLISH_NAME"]).strip(), "parent": re.sub(r"\s+", " ", p["ENGLISH_NAME_ALT"] or "").strip(),
                      "community": (p["COMMUNITY"] or "").strip(), "lat": lat, "lon": lon, "corp": p["SERVICE_TYPE_DETAIL"] == "Corporation"})
    print(f"MOHSERLO points: {len(sites)}")

    # ---- dedupe: same normalized name, or within 300 m AND same parent system (keep the Corporation point)
    sites.sort(key=lambda s: not s["corp"])
    kept, removed = [], []
    for s in sites:
        dup = next((k for k in kept if norm(k["name"]) == norm(s["name"]) or
                    (hav((k["lat"], k["lon"]), (s["lat"], s["lon"])) < 0.3 and norm(k["parent"]) == norm(s["parent"]))), None)
        (removed if dup else kept).append(s)
    print(f"Duplicates removed: {len(removed)} -> {len(kept)} sites", [s["name"] for s in removed])
    sites = kept

    # ---- match to CIHI rows
    cihi = read_beds(bp)
    by_alias = {}
    for i, r in enumerate(cihi):
        for a in r["aliases"]:
            by_alias.setdefault(a, set()).add(i)
    by_name = {r["name"]: i for i, r in enumerate(cihi)}
    how = {"alias": 0, "exact": 0, "fuzzy": 0, "community": 0}
    for s in sites:
        s["row"], keys = None, [s["parent"], s["name"].split(" - ")[0], s["name"]]
        if s["name"] in ALIASES:
            s["row"] = by_name[ALIASES[s["name"]]]; how["alias"] += 1; continue
        for k in map(norm, keys):  # exact
            rows = by_alias.get(k, set())
            if len(rows) > 1:  # shared alias (e.g. 'The Ottawa Hospital' and its Heart Institute row): prefer the row whose full name is the key
                rows = {i for i in rows if norm(cihi[i]["name"]) == k} or rows
            if len(rows) == 1:
                s["row"] = next(iter(rows)); how["exact"] += 1; break
        if s["row"] is None:  # fuzzy
            best = max(((difflib.SequenceMatcher(None, norm(k), a).ratio(), i) for k in keys if norm(k)
                        for a, ix in by_alias.items() for i in ix), default=(0, None))
            if best[0] >= FUZZ:
                s["row"] = best[1]; how["fuzzy"] += 1
        if s["row"] is None:  # community name equals a CIHI hospital name
            c = norm(s["community"])
            if c in by_alias and len(by_alias[c]) == 1:
                s["row"] = next(iter(by_alias[c])); how["community"] += 1
    matched = [s for s in sites if s["row"] is not None]
    print(f"Site match rate: {len(matched)}/{len(sites)} = {100*len(matched)/len(sites):.1f}%  by method {how}")
    print("Unmatched sites:", [f'{s["name"]} ({s["community"]})' for s in sites if s["row"] is None])
    for s in matched:
        print(f"   {s['name']}  ->  {cihi[s['row']]['name']}")

    rows_hit = {s["row"] for s in matched}
    tot_beds = sum(r["beds"] or 0 for r in cihi)
    miss = [r for i, r in enumerate(cihi) if i not in rows_hit]
    miss_beds = sum(r["beds"] or 0 for r in miss)
    print(f"CIHI rows with no site: {len(miss)}/{len(cihi)}; beds {miss_beds:.0f} of {tot_beds:.0f} = {100*miss_beds/tot_beds:.1f}%")
    print("Unmatched CIHI rows:", [(r["name"], r["beds"]) for r in miss])
    nobed = [r["name"] for i, r in enumerate(cihi) if r["beds"] is None and i in rows_hit]
    print("Matched CIHI rows with no bed count (suppressed):", nobed)

    # ---- bed weights: a CIHI row's beds are split equally across the sites that matched it
    cnt = {}
    for s in matched:
        cnt[s["row"]] = cnt.get(s["row"], 0) + 1
    for s in sites:
        b = cihi[s["row"]]["beds"] if s["row"] is not None else None
        s["beds"] = b / cnt[s["row"]] if b else None

    # ---- fly-in exclusion
    fly = [s for s in sites if s["parent"] == FLY_IN_PARENT]
    north = [s["name"] for s in sites if s["lat"] > 50.5]
    print("Sites north of 50.5N:", north)
    fly_names = [s["name"] for s in fly]
    fly_beds = sum(s["beds"] or 0 for s in fly)
    assert set(fly_names) <= set(north), "fly-in sites should all be far north"
    road = [s for s in sites if s["parent"] != FLY_IN_PARENT]
    print(f"Fly-in excluded: {len(fly)} {fly_names}, {fly_beds:.0f} beds")

    have = [s["beds"] for s in road if s["beds"]]
    med, p25 = st.median(have), st.quantiles(have, n=4)[0]
    supp = [s for s in road if not s["beds"] and s["row"] is not None]   # CIHI suppressed -> median
    nomatch = [s for s in road if not s["beds"] and s["row"] is None]    # no CIHI row -> 25th percentile
    for s in road:
        s["imp"] = not s["beds"]
        if s["imp"]:
            s["beds"] = med if s["row"] is not None else p25
        s["beds"] = round(s["beds"], 1)
    print(f"Imputed: {len(supp)} suppressed at median {med:.1f}: {[s['name'] for s in supp]}")
    print(f"Imputed: {len(nomatch)} unmatched at 25th pct {p25:.1f}: {[s['name'] for s in nomatch]}")
    road.sort(key=lambda s: (s["lat"], s["lon"]))
    N = len(road)

    # ---- p-median by exhaustive search
    C = len(CANDIDATES)
    D = [[hav((s["lat"], s["lon"]), (c[1], c[2])) * CIRCUITY for c in CANDIDATES] for s in road]
    W = [s["beds"] for s in road]
    cols = [[D[i][j] for i in range(N)] for j in range(C)]
    res = {}
    tot = sum(W)
    for p in range(1, MAX_P + 1):
        n = math.comb(C, p)
        print(f"p={p}: exhaustive search over {n} combinations")
        best = (1e18, None)
        for combo in itertools.combinations(range(C), p):
            cs = [cols[j] for j in combo]
            obj = sum(w * min(t) for w, t in zip(W, zip(*cs)))
            if obj < best[0]:
                best = (obj, combo)
        combo = tuple(sorted(best[1], key=lambda j: CANDIDATES[j][2]))  # west to east
        asg = [min(range(p), key=lambda k: D[i][combo[k]]) for i in range(N)]
        km = [D[i][combo[asg[i]]] for i in range(N)]
        mx = max(range(N), key=lambda i: km[i])
        share = lambda h: sum(w for w, d in zip(W, km) if d / KMH <= h) / tot
        res[p] = {"dcs": list(combo), "obj": best[0], "avg_km": best[0] / tot, "max_km": km[mx], "max_h": mx,
                  "s2": share(2), "s4": share(4), "s8": share(8), "assign": asg, "km": km}
        print(f"   DCs {[CANDIDATES[j][0] for j in combo]} avg {res[p]['avg_km']:.1f} km, max {km[mx]:.0f} km ({road[mx]['name']}), "
              f"<=2h {share(2):.1%} <=4h {share(4):.1%} <=8h {share(8):.1%}")

    # ---- self-checks
    for p in range(2, MAX_P + 1):
        assert res[p]["obj"] <= res[p - 1]["obj"] + 1e-6, "objective must not increase with p"
    for p, r in res.items():
        for i in range(N):
            assert abs(r["km"][i] - min(D[i][j] for j in r["dcs"])) < 1e-9, "not nearest open DC"
        assert 0 <= r["s2"] <= r["s4"] <= r["s8"] <= 1 and len(r["dcs"]) == p
    assert all(w > 0 for w in W)

    # ---- cost model (same math as the browser)
    def cost(p, pal, per_km, fixed):
        r = res[p]
        t = sum(max(1, math.ceil(round(w * pal / TRUCK, 9))) * 2 * k * per_km * 52 for w, k in zip(W, r["km"]))
        return t, t + p * fixed
    costs = {p: cost(p, DEFAULTS["pallets"], DEFAULTS["per_km"], DEFAULTS["dc_fixed"]) for p in res}
    pstar = min(costs, key=lambda p: costs[p][1])
    for p, (t, n) in costs.items():
        print(f"p={p}: transport ${t/1e6:.2f}M + fixed ${p*DEFAULTS['dc_fixed']/1e6:.2f}M = ${n/1e6:.2f}M{'  <- p*' if p == pstar else ''}")
    print(f"p* at defaults = {pstar}; saving vs 1 DC = {100*(1-costs[pstar][1]/costs[1][1]):.1f}%")

    out = {
        "as_of": "2026-12-13",  # date the source files were pulled
         "circuity": CIRCUITY, "kmh": KMH, "truck_pallets": TRUCK,
        "defaults": DEFAULTS, "total_beds": round(tot),
        "candidates": [{"name": c[0], "lat": c[1], "lon": c[2]} for c in CANDIDATES],
        "hospitals": [{"n": s["name"], "c": s["community"], "lat": round(s["lat"], 5), "lon": round(s["lon"], 5),
                       "b": s["beds"], "imp": s["imp"]} for s in road],
        "scenarios": [{"p": p, "dcs": r["dcs"], "avg_km": round(r["avg_km"], 2), "max_km": round(r["max_km"], 1), "max_h": r["max_h"],
                       "s2": round(r["s2"], 4), "s4": round(r["s4"], 4), "s8": round(r["s8"], 4),
                       "assign": r["assign"], "km": [round(k, 1) for k in r["km"]]} for p, r in res.items()],
        "fly_in": {"names": fly_names, "beds": round(fly_beds)},
        "stats": {"sites_raw": len(gj["features"]), "merged": [s["name"] for s in removed], "dupes": len(removed), "sites": len(sites), "matched": len(matched),
                  "road_sites": N, "imputed": sum(s["imp"] for s in road), "imp_supp": len(supp), "imp_nomatch": len(nomatch), "median_beds": round(med, 1), "p25_beds": round(p25, 1),
                  "cihi_rows": len(cihi), "cihi_unmapped": len(miss), "cihi_unmapped_share": round(miss_beds / tot_beds, 4),
                  "cihi_unmapped_names": [r["name"] for r in miss]},
    }
    path = Path(__file__).with_name("data.json")
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size = path.stat().st_size
    print(f"data.json {size/1024:.1f} KB")
    assert size < 150_000


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
