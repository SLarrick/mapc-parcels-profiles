"""Count land parcels (FEE + TAX polygons) in MassGIS's own per-town parcel files,
as an independent check on the MAPC layer's counts.

Writes data/massgis_check.json: {muni_id: {massgis_parcels, massgis_file_date}}.
Usage: python3 scripts/validate_massgis.py [muni_id ...]   (default: NSTF towns)
"""
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import shapefile

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "massgis"
BUCKET = "https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/"
NSTF = [30, 71, 92, 107, 119, 144, 166, 168, 184, 196, 229, 252, 258, 291, 298, 320]


def main(ids):
    listing = urllib.request.urlopen(
        BUCKET + "?list-type=2&prefix=shapefiles/l3parcels/", timeout=120).read().decode()
    files = {int(m.group(2)): (m.group(1), m.group(3)[:10]) for m in re.finditer(
        r"<Key>(shapefiles/l3parcels/L3_SHP_M(\d+)_[^<]*\.zip)</Key><LastModified>([^<]*)<", listing)}
    RAW.mkdir(parents=True, exist_ok=True)
    out_path = ROOT / "data" / "massgis_check.json"
    out = json.loads(out_path.read_text()) if out_path.exists() else {}
    for mid in ids:
        key, date = files[mid]
        local = RAW / Path(key).name
        if not local.exists():
            urllib.request.urlretrieve(BUCKET + key, local)
        zf = zipfile.ZipFile(local)
        name = [n for n in zf.namelist() if "TAXPAR" in n.upper() and n.lower().endswith(".dbf")][0]
        rdr = shapefile.Reader(dbf=io.BytesIO(zf.read(name)), encoding="latin-1")
        n = sum(1 for r in rdr.iterRecords(fields=["POLY_TYPE"]) if r["POLY_TYPE"] in ("FEE", "TAX"))
        out[str(mid)] = {"massgis_parcels": n, "massgis_file_date": date}
        print(mid, n, date)
    out_path.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or NSTF)
