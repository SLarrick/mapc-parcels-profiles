"""Write one parcel-map data file per town for the dashboard's map.

Each file is JSON {rows, meta}. A row is one land parcel (FEE or TAX), including
parcels the layer leaves without a town that assign_unassigned.py placed here:
  id    MAPC layer objectid
  sqft  mapped area in square feet
  addr  site address
  g     outline in EPSG:26986 meters, simplified to 0.5 m and rounded to 1 m:
        rings separated by ";", each "x,y,dx,dy,dx,dy..." (first point absolute,
        then differences from the previous point)

Usage: python3 scripts/build_map_files.py [muni_id ...]   (default: NSTF towns)
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "maps"
PARCELS = ("https://geo.mapc.org/server/rest/services/gisdata/"
           "Massachusetts_Land_Parcels/FeatureServer/0/query")
SQFT_PER_M2 = 10.7639104167
NSTF = [30, 71, 92, 107, 119, 144, 166, 168, 184, 196, 229, 252, 258, 291, 298, 320]


def query(params):
    params["f"] = "json"
    req = urllib.request.Request(PARCELS, data=urllib.parse.urlencode(params).encode())
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def encode(rings):
    parts = []
    for ring in rings:
        px = py = 0
        nums = []
        for i, (x, y) in enumerate(ring):
            x, y = int(round(x)), int(round(y))
            nums += [x, y] if i == 0 else [x - px, y - py]
            px, py = x, y
        parts.append(",".join(map(str, nums)))
    return ";".join(parts)


def main(ids):
    extra = {}
    for oid, mid in json.loads((ROOT / "data" / "unassigned_assignments.json").read_text()).items():
        extra.setdefault(int(mid), []).append(oid)
    OUT.mkdir(parents=True, exist_ok=True)
    code = Path(__file__).read_text()
    for mid in ids:
        tw = f"(muni_id={mid} OR objectid IN ({','.join(extra[mid])}))" if extra.get(mid) else f"muni_id={mid}"
        rows, off = [], 0
        while True:
            d = query(dict(where=f"{tw} AND poly_type IN ('FEE','TAX')",
                           outFields="objectid,site_adr_m,Shape__Area", returnGeometry="true",
                           maxAllowableOffset=0.5, resultOffset=off, resultRecordCount=2000,
                           orderByFields="objectid"))
            for f in d["features"]:
                a = f["attributes"]
                rows.append({"id": a["objectid"], "sqft": round(a["Shape__Area"] * SQFT_PER_M2),
                             "addr": a["site_adr_m"] or "", "g": encode(f["geometry"]["rings"])})
            off += 2000
            if not d.get("exceededTransferLimit"):
                break
        meta = [{"label": "Source", "value": "MAPC Massachusetts Land Parcels FeatureServer, "
                                             "FEE and TAX polygons, simplified 0.5 m"},
                {"label": "build_map_files.py", "type": "code", "lang": "python", "value": code}]
        path = OUT / f"map_{mid}.json"
        path.write_text(json.dumps({"rows": rows, "meta": meta}, separators=(",", ":")))
        print(f"{mid}: {len(rows)} parcels, {path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or NSTF)
