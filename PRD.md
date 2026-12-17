# PRD: MAPC Parcel Profiles dashboard

**Version 3. Updated December 17, 2026.**

- **Status:** pilot live for the 16 North Shore Task Force (NSTF) towns. Data is computed for all 101 MAPC municipalities.
- **Dashboard:**
  - Website: https://slarrick.github.io/mapc-parcels-profiles/ (GitHub Pages)
  - Claude artifact, for testers' comments: https://claude.ai/artifact/W5FHfA9yJjBLM7N9c2aFbu (private until shared)

## 1. Goal

A dashboard where a planner picks one MAPC municipality and sees summary metrics for its parcels:
- how many there are
- how big they are
- how densely they're packed
- how they compare with the town's population

The pilot is the NSTF subregion, so the numbers can be validated before opening all 101 municipalities.

## 2. Users and uses

- **MAPC staff and municipal planners.** They use it to describe a town's land pattern, to compare towns, and to answer "how many lots, and how big?" quickly.
- **Analysts who need the parcels themselves.** They download the town's parcel file in a GIS format.

## 3. Data sources

| Input | Source | Notes |
|---|---|---|
| Parcels | MAPC Massachusetts Land Parcels FeatureServer: `geo.mapc.org/server/rest/services/gisdata/Massachusetts_Land_Parcels/FeatureServer/0` | Statistics are computed on the server (count, min, max, mean, median via `percentile_cont`). Geometry is EPSG:26986. `Shape__Area` is in m². |
| Population | DataCommon dataset 316, table `demo_pop_estimates_m` | 2024 estimate, joined on `muni_id` |
| Land area | 2020 Census Gazetteer, county subdivisions (`ALAND`) | Water excluded. Joined through DataCommon's `_datakeys_census_xw_mu`. |
| Subregion and community type | DataCommon `_datakeys_muni_all` | The NSTF tag drives the pilot list. |
| Town boundaries, count check | MassGIS: `townssurvey_shp`, and the L3 parcel files per town | Used for placing parcels by location and for the count check |
| Downloads | MAPC parcel downloads: `mapc-parcels-downloads.s3.amazonaws.com/latest/` | Links for all 351 Massachusetts towns are in `data/town_links.json`. |

## 4. Definitions (decided)

1. **Parcel.**
   - A land parcel is a `FEE` or `TAX` polygon, so a condo complex counts once.
   - `TAX` polygons are standalone lots, not overlays. A test of 24 found no overlaps.
   - Street, private-way, rail and water polygons are excluded.
2. **Parcel size.** Mapped polygon area, shown in square feet first and acres second. The assessor `lot_size` field isn't used because it contains large errors.
3. **Tiny parcels are kept.** Every parcel under 500 sq ft has an owner and an assessed value. They're real ownership parcels such as remnant strips, rear lots and utility lots, not drawing errors. The smallest-parcel card shows them as they are.
4. **Land area excludes water.** Parcels per square mile divides by Census land area. Total parcel area isn't used as the denominator: parcels per square mile would then just be the inverse of the average parcel size.
5. **Population** is the 2024 estimate.
6. **Principal building.**
   - The rule is `bld_area > 0 AND bldg_val > 0`, excluding land use 106 (accessory land, such as a lot holding only a garage).
   - It's used for "smallest parcel with a principal building".
7. **Town assignment.**
   - About 26,000 parcels statewide have no `muni_id`. Each is placed by the point its `LOC_ID` encodes, inside the MassGIS town survey boundaries.
   - About 230 of those points fall just past the coastal survey line: piers, ledges and islets, usually 2 to 9 m out. For these, three fallbacks are tried in order:
     1. a point guaranteed to be inside the polygon
     2. the town the parcel overlaps most
     3. the nearest town within 100 m
   - 5 offshore islets with no address stay unplaced (3 near Nantucket, 1 near Essex, 1 near Wellfleet).

## 5. Metrics

| Metric | Definition |
|---|---|
| Number of parcels | Count of land parcels, with the number that are `TAX` polygons |
| Largest parcel | Maximum area in sq ft and acres, with its address |
| Smallest parcel | Minimum area in sq ft and acres, with its address, plus the count of parcels under 500 sq ft |
| Smallest parcel with a principal building | As above, limited to parcels that meet the principal-building rule |
| Median and average parcel size | In sq ft and acres |
| Parcels per square mile | Parcel count ÷ 2020 Census land area. A note gives the share of land the parcels cover; streets fill most of the rest. |
| Parcels per capita | Parcel count ÷ 2024 population, also shown per 1,000 residents |
| Parcels by size | Histogram of parcel counts by size range |
| Count check | Dashboard count minus the MassGIS L3 count of `FEE` + `TAX` polygons, with the MassGIS file date |

## 6. Features

### Built

- **Town picker:** one town at a time, from the 16 NSTF towns.
- **Summary line and chips:** parcels, median size and density, plus community type, land area and population.
- **Parcel map:**
  - Simple outlines only, with no fill. A choropleth was tried and dropped as visually noisy.
  - The default view shows the whole town, outlying islands included.
  - You can zoom, pan, or use "All" to reset, and hovering over a parcel shows its address, sq ft and acres.
  - Map files are simplified to 0.5 m.
- **"Show on map"** on the largest, smallest and smallest-with-building cards:
  - Zooms to that parcel and highlights it with a double outline. Tiny parcels also get a locator ring.
  - A label at the top of the map names the parcel.
  - Pressing the button again zooms back out.
  - There are no markers on the map otherwise.
- **Download parcels menu**, linking to the town's file in three formats:
  - GeoJSON, with every assessor field
  - GeoPackage, with every assessor field
  - Light GeoJSON, with key fields only, for web maps
  - File sizes are shown. A note says the files hold parcels as the source layer tags them, so a few coastal parcels the dashboard places by location may be missing (8 in Nahant, for example).
- **Histogram ("Parcels by size"):**
  - Size ranges widen as parcels get bigger: under 1,000 / 1,000–1,500 / 1,500–2,500 / 2,500–4,000 / 4,000–6,000 / 6,000–10,000 / 10,000–15,000 / 15,000–25,000 sq ft / 25,000 sq ft–1 acre / 1–2 / 2–5 / 5–10 / 10+ acres.
  - The bar holding the median is darker, and hovering shows each bar's count and share.
- **"All towns" table:**
  - Sortable on every column; empty values always sort last.
  - Includes the MassGIS count check.
- **Notes:** definitions, sources and caveats, plus the code of the build scripts.
- **MAPC styling:**
  - MAPC logo, Open Sans, MAPC colors (charcoal text, denim accent, blue ramp).
  - Sentence case, and no text smaller than 12px.

### Later (not yet built)

1. **All 101 municipalities**, with a subregion filter or picker.
2. **Compare towns:** two or more towns side by side.
3. **Combined metrics for selected towns.**
   - Counts, sums, min and max combine from per-town figures.
   - A combined median can't. It needs a live server query (the FeatureServer allows browser requests) or the per-parcel areas, which are already in the map files.
4. Optionally, add the parcels placed by location to the download files, so downloads match the dashboard counts.

## 7. Pipeline

```
assign_unassigned.py   → data/unassigned_assignments.json   (parcels with no town, placed by location)
build_metrics.py       → data/town_metrics.json / .csv      (all 101 towns, about 6 minutes)
validate_massgis.py    → data/massgis_check.json            (NSTF count check against MassGIS L3 files)
export_dashboard_data.py → data/dashboard_towns.json        (display table + download links)
build_map_files.py     → data/maps/map_<muni_id>.json       (simplified outlines + area + address)
```

The dashboard (`dashboard/index.html`) reads `dashboard_towns.json` and one map file per town. The histogram is computed in the page from the map file.

The same page is published two ways:
- as the Claude artifact
- as a static website: `build_site.py` builds it into `_site/`, and a GitHub Actions workflow deploys it to GitHub Pages

## 8. Validation results (NSTF)

- **Parcel counts:** 14 of 16 towns match MassGIS exactly.
  - Essex is 1 below, because of the one unplaced offshore islet.
  - Marblehead is 6 above: MAPC's release has 6 parcels that the MassGIS file doesn't.
  - Before parcels were placed by location, MAPC's counts were 8 to 101 below MassGIS in every town.
- **Totals:** 93,943 land parcels across the NSTF, and 847,048 across all 101 MAPC municipalities.
- **Ranges:**
  - Parcels per square mile run from 153 (Essex) to 1,808 (Marblehead).
  - Median parcel size runs from 5,903 sq ft (Salem) to 44,631 sq ft (Topsfield).
- **Parcel coverage of land** runs from 78% to 102%. A figure above 100% means mapped parcels extend past Census land into tidal flats or water.
- **Extremes:** the build checks that each town's largest and smallest parcel records match the server's min and max. Each card links to a street map of its address for spot checks.
  - Spot checks led to the land use 106 exclusion. With it, Salem's smallest parcel with a building is 124 Derby St (716 sq ft) rather than a garage lot.
  - Not every address has been checked by hand.
- **Population and land area:** taken directly from DataCommon and the Census Gazetteer, with no adjustments.

## 9. Known limitations

- 5 offshore islets statewide have no town.
- Parcel counts reflect how each town maps its lots. For example, Quincy and Pembroke map many lots as `TAX`.
- Map outlines are simplified to 0.5 m, so the statistics use the full-resolution areas from the server.
- Download files can be missing a few coastal parcels (see section 6).

## 10. Version history

- **v1 (MVP):** metric cards, town picker and notes for the 16 NSTF towns.
- **v2:**
  - Smallest parcel with a principal building.
  - Parcel count check against MassGIS, and parcels with no town placed by location.
  - Parcel map, MAPC styling and logo.
- **v3:**
  - Map simplified to outlines only, with "Show on map" toggles in place of markers.
  - Parcels-by-size histogram and sortable table.
  - Coastal fallbacks for town assignment (230 more parcels placed; 5 remain).
- **v3.1:**
  - Default map view shows the whole town.
  - Download parcels menu with GeoJSON, GeoPackage and light GeoJSON.
  - This PRD.
- **v3.2:** static website on GitHub Pages, built from the same page as the artifact (see README).
