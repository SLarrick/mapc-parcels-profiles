"""Turn data/town_metrics.json into the dashboard's data file: {rows, meta}.

Values are rounded to the precision the dashboard prints, so each figure on the
page equals its cell. Exact values stay in data/town_metrics.csv.

Usage: python3 scripts/export_dashboard_data.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQFT_PER_ACRE = 43560.0


def sig(x, n=3):
    """Round to n significant figures (for tiny acre values)."""
    if not x:
        return 0
    return round(x, -int(math.floor(math.log10(abs(x)))) + (n - 1))


def acres(sqft):
    a = sqft / SQFT_PER_ACRE
    return round(a, 2) if a >= 0.1 else sig(a, 2)


def sqft_r(v):
    return round(v, 1) if v < 100 else round(v)


def main():
    src = json.loads((ROOT / "data" / "town_metrics.json").read_text())
    m = src["meta"]
    mg_path = ROOT / "data" / "massgis_check.json"
    mg = json.loads(mg_path.read_text()) if mg_path.exists() else {}
    # per-town download links (MAPC parcel downloads bucket), keyed by muni_id
    links_path = ROOT / "data" / "town_links.json"
    links = json.loads(links_path.read_text()) if links_path.exists() else {}
    rows = []
    for t in src["towns"]:
        rows.append({
            "muni_id": t["muni_id"],
            "name": t["name"],
            "subregion": t["subregion"],
            "community_type": t["community_type"],
            "parcels": t["parcels"],
            "parcels_fee": t["parcels_fee"],
            "parcels_tax": t["parcels_tax"],
            "excluded_polygons": t["excluded_polygons"],
            "parcels_assigned_by_location": t["parcels_assigned_by_location"],
            "largest_sqft": sqft_r(t["largest_sqft"]),
            "largest_acres": acres(t["largest_sqft"]),
            "largest_address": t["largest_address"] or "(no address)",
            "largest_loc_id": t["largest_loc_id"],
            "largest_objectid": t["largest_objectid"],
            "smallest_sqft": sqft_r(t["smallest_sqft"]),
            "smallest_acres": acres(t["smallest_sqft"]),
            "smallest_address": t["smallest_address"] or "(no address)",
            "smallest_loc_id": t["smallest_loc_id"],
            "smallest_objectid": t["smallest_objectid"],
            "smallest_built_sqft": sqft_r(t["smallest_built_sqft"]) if t["smallest_built_sqft"] else None,
            "smallest_built_acres": acres(t["smallest_built_sqft"]) if t["smallest_built_sqft"] else None,
            "smallest_built_address": t["smallest_built_address"] or "(no address)",
            "smallest_built_objectid": t["smallest_built_objectid"],
            "parcels_under_500_sqft": t["parcels_under_500_sqft"],
            "mean_sqft": round(t["mean_sqft"]),
            "mean_acres": acres(t["mean_sqft"]),
            "median_sqft": round(t["median_sqft"]),
            "median_acres": acres(t["median_sqft"]),
            "land_area_sqmi": round(t["land_area_sqmi"], 2),
            "population": t["population"],
            "population_year": int(t["population_year"]),
            "parcels_per_sqmi": round(t["parcels_per_sqmi"]),
            "parcels_per_capita": round(t["parcels_per_capita"], 3),
            "parcels_per_1000_residents": round(1000 * t["parcels_per_capita"]),
            "parcel_area_pct_of_land": round(100 * t["parcel_coverage_of_land"]),
            "statewide_parcels_without_town": m["statewide_parcels_without_town"],
            "massgis_parcels": mg.get(str(t["muni_id"]), {}).get("massgis_parcels"),
            "massgis_file_date": mg.get(str(t["muni_id"]), {}).get("massgis_file_date"),
        })
        r = rows[-1]
        r["parcels_minus_massgis"] = (r["parcels"] - r["massgis_parcels"]
                                      if r["massgis_parcels"] is not None else None)
        lk = links.get(str(t["muni_id"]), {})
        for f in ("geojson", "gpkg", "map"):
            r[f"download_{f}_url"] = lk.get(f)
            r[f"download_{f}_size"] = lk.get(f"{f}_size")
    meta = [
        {"label": "Parcels", "value": m["parcel_release"] + "; " + m["parcel_definition"]},
        {"label": "Population", "value": m["population_source"]},
        {"label": "Land area", "value": m["land_area_source"]},
        {"label": "Town assignment", "value": m["town_assignment"]},
        {"label": "Principal building", "value": m["principal_building_rule"]},
        {"label": "Count check", "value": "MassGIS L3 parcel files per town (FEE + TAX polygons), see validate_massgis.py"},
        {"label": "Downloads", "value": "Per-town parcel files (GeoJSON, GeoPackage, light GeoJSON) from mapc-parcels-downloads.s3.amazonaws.com/latest/, listed in data/town_links.json"},
        {"label": "Built", "value": m["built"]},
        {"label": "build_metrics.py", "type": "code", "lang": "python",
         "value": (ROOT / "scripts" / "build_metrics.py").read_text()},
        {"label": "assign_unassigned.py", "type": "code", "lang": "python",
         "value": (ROOT / "scripts" / "assign_unassigned.py").read_text()},
        {"label": "validate_massgis.py", "type": "code", "lang": "python",
         "value": (ROOT / "scripts" / "validate_massgis.py").read_text()},
        {"label": "export_dashboard_data.py", "type": "code", "lang": "python",
         "value": Path(__file__).read_text()},
    ]
    out = ROOT / "data" / "dashboard_towns.json"
    out.write_text(json.dumps({"rows": rows, "meta": meta}))
    print(f"wrote {len(rows)} rows -> {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
