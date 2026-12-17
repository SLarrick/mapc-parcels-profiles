"""Assign MAPC-layer parcels that have no town (muni_id IS NULL) to a town.

Each parcel's LOC_ID encodes a point inside the parcel: "F_x_y" in State Plane
US survey feet, "M_x_y" in State Plane meters (EPSG:26986). That point is
located in the MassGIS town survey boundaries (TOWN_ID = muni_id).

Parcels whose LOC_ID point misses every town (mostly coastal: piers, ledges,
small islands just past the surveyed shoreline) fall back to, in order: a point
inside the parcel polygon, the town the polygon overlaps most, and the nearest
town within NEAREST_M meters.

Writes data/unassigned_assignments.json: {objectid: muni_id}.
Usage: python3 scripts/assign_unassigned.py
"""
import json
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

import shapefile
from shapely import STRtree
from shapely.geometry import Point, Polygon, shape

ROOT = Path(__file__).resolve().parent.parent
TOWNS = ROOT / "data" / "raw" / "towns" / "TOWNSSURVEY_POLYM.shp"
TOWNS_URL = ("https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/"
             "shapefiles/state/townssurvey_shp.zip")
PARCELS = ("https://geo.mapc.org/server/rest/services/gisdata/"
           "Massachusetts_Land_Parcels/FeatureServer/0/query")
US_FT = 1200 / 3937  # meters per US survey foot
NEAREST_M = 100


def loc_point(loc_id):
    try:
        kind, x, y = loc_id.split("_")[:3]
        x, y = float(x), float(y)
    except (AttributeError, ValueError):
        return None
    if kind == "F":
        x, y = x * US_FT, y * US_FT
    elif kind != "M":
        return None
    return Point(x, y)


def fetch_unassigned():
    rows, off = [], 0
    while True:
        p = dict(f="json", where="muni_id IS NULL", outFields="objectid,loc_id,poly_type",
                 returnGeometry="true", resultOffset=off, resultRecordCount=2000,
                 orderByFields="objectid")
        with urllib.request.urlopen(PARCELS + "?" + urllib.parse.urlencode(p), timeout=180) as r:
            d = json.load(r)
        rows += [{**f["attributes"], "rings": (f.get("geometry") or {}).get("rings")} for f in d["features"]]
        off += 2000
        if not d.get("exceededTransferLimit"):
            return rows


def main():
    if not TOWNS.exists():
        import io, zipfile
        TOWNS.parent.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(TOWNS_URL, timeout=300).read())).extractall(TOWNS.parent)
    reader = shapefile.Reader(str(TOWNS))
    geoms, ids = [], []
    for sr in reader.iterShapeRecords():
        geoms.append(shape(sr.shape.__geo_interface__))
        ids.append(int(sr.record["TOWN_ID"]))
    tree = STRtree(geoms)

    rows = fetch_unassigned()
    out, why = {}, Counter()
    def inside(pt):
        return next((i for i in tree.query(pt) if geoms[i].contains(pt)), None)

    for r in rows:
        town, how = None, None
        pt = loc_point(r["loc_id"])
        if pt is not None:
            town, how = inside(pt), "LOC_ID point"
        poly = None
        if town is None and r["rings"]:
            poly = Polygon(r["rings"][0])
            if not poly.is_valid:
                poly = poly.buffer(0)
            if not poly.is_empty:
                town, how = inside(poly.representative_point()), "point inside polygon"
                if town is None:
                    ov = [(geoms[i].intersection(poly).area, i) for i in tree.query(poly)]
                    ov = [o for o in ov if o[0] > 0]
                    if ov:
                        town, how = max(ov)[1], "largest overlap"
                    else:
                        i = tree.nearest(poly)
                        if geoms[i].distance(poly) <= NEAREST_M:
                            town, how = i, f"nearest town within {NEAREST_M} m"
        if town is None:
            why[f"unassigned ({r['poly_type']})"] += 1
            continue
        out[str(r["objectid"])] = ids[town]
        why[how] += 1
    (ROOT / "data" / "unassigned_assignments.json").write_text(json.dumps(out))
    print(f"{len(rows)} parcels without a town: {dict(why)}")


if __name__ == "__main__":
    main()
