# MAPC parcel profiles

Per-municipality parcel summary metrics for the 101 MAPC municipalities. The dashboard pilot shows the 16 North Shore Task Force (NSTF) towns.

Dashboard:
- Website (GitHub Pages): https://slarrick.github.io/mapc-parcels-profiles/
- Claude artifact (for testing and comments): https://claude.ai/artifact/W5FHfA9yJjBLM7N9c2aFbu

Product requirements, decisions and validation results: [PRD.md](PRD.md).

## Rebuild the data

```bash
python3 scripts/assign_unassigned.py      # places parcels the layer leaves without a town (LOC_ID point in MassGIS town boundaries, with coastal fallbacks)
python3 scripts/build_metrics.py          # per-town statistics (~6 min), writes data/town_metrics.json and .csv
python3 scripts/validate_massgis.py       # MassGIS land-parcel counts for the NSTF towns (data/massgis_check.json)
python3 scripts/export_dashboard_data.py  # writes data/dashboard_towns.json (the file attached to the dashboard), with download links from data/town_links.json
python3 scripts/build_map_files.py        # simplified parcel outlines per town, data/maps/map_<muni_id>.json
```

Needs `pip install pyshp shapely`. `data/raw/` (MassGIS downloads, about 110 MB) isn't in the repository; the scripts download it again. Network hosts: geo.mapc.org, datacommon.mapc.org, www2.census.gov, s3.us-east-1.amazonaws.com (MassGIS downloads).

The dashboard page itself is in `dashboard/` (`index.html`, `fonts.css` with Open Sans under the SIL Open Font License); `assets/mapc-logo-galaxy.svg` is the logo it inlines.

## Definitions

- Parcel: a polygon in MAPC's Massachusetts Land Parcels layer with `poly_type` FEE or TAX. A condo complex is one polygon. Street, private-way, rail and water polygons are excluded.
- Parcel size: mapped area (`Shape__Area`, m² in EPSG:26986), converted to sq ft and acres. The assessor `lot_size` field is not used because it holds large errors.
- Land area: 2020 Census Gazetteer county subdivisions, `ALAND` (water excluded). It is joined to `muni_id` through DataCommon's `_datakeys_census_xw_mu`.
- Population: DataCommon dataset 316 (`demo_pop_estimates_m`), 2024 estimate.
- Town assignment: about 26,000 parcels statewide have no `muni_id` in the layer; each is placed by the point its `LOC_ID` encodes ("F_" State Plane feet, "M_" meters) in MassGIS town survey boundaries. About 230 of those points fall just past the coastal survey line (piers, ledges, islets), so they fall back in turn to a point inside the polygon, the town with the largest overlap, then the nearest town within 100 m. 5 offshore islets stay unplaced. After this, 14 of the 16 NSTF towns match MassGIS's own land-parcel count exactly; Essex is 1 short (an unplaced islet) and Marblehead is 6 over (parcels only in MAPC's release).
- Histogram: computed in the page from each town's map file, in size ranges that widen as parcels get bigger (1,000 sq ft steps for house lots up to 10+ acres).
- Downloads: the page links each town's GeoJSON, GeoPackage and light GeoJSON from MAPC's parcel downloads (`data/town_links.json`, keyed by `muni_id`, all 351 Massachusetts towns). These files hold parcels as the source layer tags them, so a few coastal parcels placed by location aren't in them.
- Smallest parcel with a principal building: `bld_area > 0 AND bldg_val > 0` and land use not 106 (accessory land with improvement).
- Tiny parcels are kept. Every parcel in the region has an assessor record, so small parcels are real ownership parcels, not drawing errors.

## Expanding to all 101 municipalities

`data/dashboard_towns.json` already holds all 101 towns. Run `build_map_files.py` and `validate_massgis.py` with the other towns' ids, upload the map files and add a `map_<muni_id>` dataset for each, then change the `subregion === 'NSTF'` filter in `pdRows` (or replace it with a subregion picker).

## Website (GitHub Pages)

`dashboard/index.html` is the single source for both the Claude artifact and the website.

- `scripts/build_site.py` wraps it in a full page and copies the data into `_site/`.
- The page runs on `site/dash-lite.js`, a small stand-in for the Claude dashboard runtime, and on d3 7.9.2 in `site/vendor/` (ISC license).
- `.github/workflows/pages.yml` rebuilds and deploys on every push to `main`.

To preview locally:

```bash
python3 scripts/build_site.py
```

```bash
python3 -m http.server -d _site 8000
```

The site needs no build tools beyond Python's standard library.

