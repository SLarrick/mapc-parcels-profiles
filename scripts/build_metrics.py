"""Build per-municipality parcel summary metrics for the MAPC region.

Sources
  Parcels    MAPC Massachusetts Land Parcels FeatureServer (server-side statistics)
  Population MAPC DataCommon dataset 316, demo_pop_estimates_m (Census estimates)
  Land area  2020 Census Gazetteer, county subdivisions, ALAND (water excluded)
  Town keys  MAPC DataCommon _datakeys_muni_all and _datakeys_census_xw_mu

Parcel definition: polygons with poly_type FEE or TAX (land parcels; a condo complex
is one polygon). Street, private-way, rail and water polygons are excluded.
Parcels the layer leaves without a town are included through
data/unassigned_assignments.json (run scripts/assign_unassigned.py first).

Usage: python3 scripts/build_metrics.py   (writes data/town_metrics.json and .csv)
"""
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data"

PARCELS = ("https://geo.mapc.org/server/rest/services/gisdata/"
           "Massachusetts_Land_Parcels/FeatureServer/0/query")
DATACOMMON = "https://datacommon.mapc.org/api/?token=datacommon&database=ds&schema=tabular"
GAZETTEER = ("https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
             "2020_Gazetteer/2020_gaz_cousubs_25.txt")

POP_YEAR = "2024"
LAND_TYPES = ("FEE", "TAX")
SMALL_SQFT = 500                 # "small parcel" context threshold
# "principal building": building area and value recorded, and not land use 106
# (accessory land with improvement, e.g. a detached garage lot)
BUILT = "bld_area > 0 AND bldg_val > 0 AND (luc_l IS NULL OR luc_l NOT LIKE '106%')"
SQFT_PER_M2 = 10.7639104167      # service geometry is EPSG:26986 (meters)
SQFT_PER_ACRE = 43560.0
SQFT_PER_SQMI = 27878400.0


def get_json(url, params=None, tries=4, post=False):
    body = None
    if params and post:
        body = urllib.parse.urlencode(params).encode()
    elif params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=180) as r:
                d = json.load(r)
            if isinstance(d, dict) and "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def parcel_query(**p):
    p["f"] = "json"
    return get_json(PARCELS, p, post=True)


def stats(where, group, defs):
    out = [{"statisticType": t, "onStatisticField": f, "outStatisticFieldName": n,
            **({"statisticParameters": {"value": 0.5}} if t == "percentile_cont" else {})}
           for n, t, f in defs]
    d = parcel_query(where=where, groupByFieldsForStatistics=group,
                     outStatistics=json.dumps(out))
    return [f["attributes"] for f in d["features"]]


def datacommon(table, extra=""):
    return get_json(f"{DATACOMMON}&table={table}&limit=50000{extra}")["rows"]


def main():
    # ---- Town keys: MAPC municipalities, subregion, community type --------------
    keys = [k for k in datacommon("_datakeys_muni_all") if k.get("rpa_acr") == "MAPC"]
    towns = {int(k["muni_id"]): {
        "muni_id": int(k["muni_id"]), "name": k["muni_name"],
        "subregion": k.get("subrg_acr"), "community_type": k.get("cmtyp08"),
    } for k in keys}
    print(f"{len(towns)} MAPC municipalities")

    # ---- Population (DataCommon 316) --------------------------------------------
    pop = {}
    for r in datacommon("demo_pop_estimates_m"):
        if r["years"] in (POP_YEAR, "2020"):
            pop.setdefault(int(r["muni_id"]), {})[r["years"]] = r["pop_est"]

    # ---- Land area (Census Gazetteer via DataCommon crosswalk) -------------------
    gaz_path = RAW / "gaz_cousubs_25.txt"
    if not gaz_path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(GAZETTEER, gaz_path)
    with open(gaz_path, encoding="utf-8") as fh:
        gaz = {r["GEOID"].strip(): r for r in
               csv.DictReader(fh, delimiter="\t")}
    xw = {int(r["muni_id"]): str(r["cosub_cn20"]).strip()
          for r in datacommon("_datakeys_census_xw_mu")}

    # ---- Parcel statistics, per town (its own parcels + reassigned ones) --------
    extra = {}
    for oid, mid in json.loads((OUT / "unassigned_assignments.json").read_text()).items():
        extra.setdefault(int(mid), []).append(oid)
    land_types = f"poly_type IN ({','.join(repr(t) for t in LAND_TYPES)})"
    defs = [("n", "count", "objectid"), ("amin", "min", "Shape__Area"),
            ("amax", "max", "Shape__Area"), ("aavg", "avg", "Shape__Area"),
            ("asum", "sum", "Shape__Area"), ("amed", "percentile_cont", "Shape__Area")]
    sq = lambda m2: m2 * SQFT_PER_M2

    def town_where(mid):
        ids = extra.get(mid)
        return f"(muni_id={mid} OR objectid IN ({','.join(ids)}))" if ids else f"muni_id={mid}"

    def extreme(where, order):
        f = parcel_query(where=where, outFields="objectid,loc_id,site_adr_m,Shape__Area",
                         orderByFields=f"Shape__Area {order}", resultRecordCount=1,
                         returnGeometry="false")["features"]
        if not f:
            return None
        a = f[0]["attributes"]
        return {"objectid": a["objectid"], "loc_id": a["loc_id"],
                "address": a["site_adr_m"], "sqft": sq(a["Shape__Area"])}

    def town_stats(mid):
        tw = town_where(mid)
        land = f"{tw} AND {land_types}"
        s = stats(land, "", defs)[0]
        if not s["n"]:
            return mid, None
        types = {a["poly_type"]: a["n"] for a in stats(tw, "poly_type", [("n", "count", "objectid")])}
        small = stats(f"{land} AND Shape__Area < {SMALL_SQFT / SQFT_PER_M2}", "",
                      [("n", "count", "objectid")])[0]["n"]
        return mid, {"s": s, "types": types, "small": small,
                     "reassigned": len(extra.get(mid, [])),
                     "largest": extreme(land, "DESC"), "smallest": extreme(land, "ASC"),
                     "smallest_built": extreme(f"{land} AND {BUILT}", "ASC")}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = dict(pool.map(town_stats, towns))

    rows = []
    for mid, t in sorted(towns.items(), key=lambda kv: kv[1]["name"]):
        res = results.get(mid)
        if not res:
            print(f"  ! no parcels for {t['name']}")
            continue
        s, types = res["s"], res["types"]
        g = gaz.get(xw.get(mid, ""))
        land_sqmi = float(g["ALAND"]) / 2589988.110336 if g else None
        p = pop.get(mid, {})
        n = s["n"]
        row = {
            **t,
            "parcels": n,
            "parcels_fee": types.get("FEE", 0),
            "parcels_tax": types.get("TAX", 0),
            "parcels_assigned_by_location": res["reassigned"],
            "excluded_polygons": sum(v for k, v in types.items() if k not in LAND_TYPES),
        }
        for k in ("largest", "smallest", "smallest_built"):
            e = res[k] or {}
            row[f"{k}_sqft"] = e.get("sqft")
            row[f"{k}_address"] = e.get("address")
            row[f"{k}_loc_id"] = e.get("loc_id")
            row[f"{k}_objectid"] = e.get("objectid")
        row.update({
            "parcels_under_500_sqft": res["small"],
            "mean_sqft": sq(s["aavg"]),
            "median_sqft": sq(s["amed"]),
            "total_parcel_sqft": sq(s["asum"]),
            "land_area_sqmi": land_sqmi,
            "population": p.get(POP_YEAR),
            "population_year": POP_YEAR,
            "population_2020": p.get("2020"),
        })
        row["parcels_per_sqmi"] = n / land_sqmi if land_sqmi else None
        row["parcels_per_capita"] = n / row["population"] if row["population"] else None
        row["parcel_coverage_of_land"] = (row["total_parcel_sqft"] / SQFT_PER_SQMI / land_sqmi
                                          if land_sqmi else None)
        # cross-check: stats extremes must equal the per-parcel lookups
        assert abs(sq(s["amax"]) - row["largest_sqft"]) < 1, t["name"]
        assert abs(sq(s["amin"]) - row["smallest_sqft"]) < 1, t["name"]
        rows.append(row)

    assigned = json.loads((OUT / "unassigned_assignments.json").read_text())
    unassigned = stats("muni_id IS NULL", "", [("n", "count", "objectid")])[0]["n"] - len(assigned)
    meta = {
        "built": time.strftime("%Y-%m-%d"),
        "parcel_release": "MAPC Massachusetts Land Parcels, October 2026 release",
        "parcel_definition": "poly_type FEE or TAX; condo complex = 1 parcel",
        "population_source": f"MAPC DataCommon dataset 316 (Census population estimates), {POP_YEAR}",
        "land_area_source": "2020 Census Gazetteer, county subdivisions (ALAND, water excluded)",
        "statewide_parcels_without_town": unassigned,
        "small_parcel_threshold_sqft": SMALL_SQFT,
        "principal_building_rule": BUILT,
        "town_assignment": "Parcels without a town in the layer are placed by their LOC_ID point in MassGIS town survey boundaries",
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "town_metrics.json").write_text(json.dumps({"meta": meta, "towns": rows}, indent=1))
    with open(OUT / "town_metrics.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} towns -> {OUT / 'town_metrics.json'}")
    missing = [r["name"] for r in rows if not r["population"] or not r["land_area_sqmi"]]
    if missing:
        print("  ! missing population or land area:", missing)


if __name__ == "__main__":
    main()
