# GeoKombajn – Lantmäteriet STAC height data insights

Status: working notes from QGIS Python Console tests  
Topic: downloading Swedish NMT / Markhöjdmodell and LIDAR from Lantmäteriet STAC / Geotorget  
Date: 2026-06-18

## Confirmed workflow

The test confirmed that this workflow works:

```text
QGIS current map view
→ transform canvas extent to EPSG:4326 bbox
→ POST https://api.lantmateriet.se/stac-hojd/v1/search
→ get STAC Items and assets
→ download asset hrefs from dl1.lantmateriet.se using Basic Authentication
→ add downloaded GeoTIFF / COPC LAZ to QGIS
```

The STAC search itself works. Direct asset download returns `401 Unauthorized` unless Basic Auth is used.

## Core lesson from the test

Do **not** hardcode a single Markhöjdmodell / NMT collection such as `mhm-62_3`.

The QGIS/Lantmäteriet browser showed many collections, for example:

```text
Markhöjdmodell 61_3
Markhöjdmodell 61_4
Markhöjdmodell 62_3
Markhöjdmodell 63_2
Markhöjdmodell 64_6
...
```

In STAC collection IDs, this appears as:

```text
mhm-61_3
mhm-61_4
mhm-62_3
mhm-63_2
mhm-64_6
...
```

Correct rule:

```text
Search by current view or ROI first.
Then accept all NMT collections where collection ID starts with "mhm-".
```

Incorrect rule:

```text
Use only mhm-62_3.
```

This would work only for one tested area and fail elsewhere.

## Authentication

Current practical method:

```text
Basic Auth with Lantmäteriet login + password
```

Important security rule:

```text
Never store Lantmäteriet username/password in source code, GitHub, project files or examples.
```

Future options:

1. Test phase: ask for username/password in a QGIS dialog.
2. Local-only config phase: read credentials from `~/.config/geokombajn/lantmateriet_auth.json`.
3. Plugin phase: use QGIS Authentication Manager or system keyring.

Suggested `.gitignore` rules for future repo:

```gitignore
# Local credentials
secrets/
*.secret
*_auth.json
lantmateriet_auth.json
.env
.env.*
```

## Collections and product logic

### NMT / Markhöjdmodell raster

Use:

```text
collection pattern = mhm-*
asset = data
type = GeoTIFF / COG GeoTIFF
```

This should be the default raster choice for GeoKombajn because it gives smaller tiles suitable for current-view or ROI-based downloads.

Do not assume the collection number. Let STAC search return the relevant area and then filter all collections starting with `mhm-`.

### Large DTM COG

Observed collection:

```text
dtm-cog
```

Use for:

```text
larger DTM COG GeoTIFF tile
```

Good for quick loading or large-area workflows, but less suitable as default if the user wants smaller tiles.

### LIDAR / point cloud

Observed collection:

```text
dsm-skoglig-copc
```

Use for:

```text
LIDAR / point cloud / COPC LAZ
```

This is heavier and should normally be downloaded only when the user explicitly requests LIDAR or point clouds.

## Default product choices

Recommended defaults:

```text
NMT raster:
  default collection rule = mhm-*
  default asset = data
  default type = GeoTIFF

LIDAR point cloud:
  default collection = dsm-skoglig-copc
  default mode = latest only

Large DTM COG:
  optional collection = dtm-cog
```

Proposed UI wording:

```text
Height data source:
[x] NMT GeoTIFF – smaller tiles, auto-detected mhm-*
[ ] DTM COG – larger tile
[ ] LIDAR COPC LAZ – latest point cloud
```

## Spatial search logic

The STAC spatial query should use EPSG:4326.

Input options:

```text
1. Current QGIS map view
2. Selected ROI polygon
3. Active layer extent
4. Custom bbox
```

For current map view:

```text
QGIS canvas extent
→ transform from map CRS to EPSG:4326
→ POST /search with bbox
```

For ROI:

```text
selected polygon
→ transform geometry to EPSG:4326
→ POST /search with intersects
```

Initial implementation can start with `bbox`. ROI/intersects can be added later.

## STAC search strategy

Recommended approach for NMT + LIDAR combined test:

```text
POST /search with bbox and no fixed collection list
→ parse returned items
→ NMT candidates = collection startswith "mhm-" and asset data is GeoTIFF
→ LIDAR candidates = collection == "dsm-skoglig-copc" and asset data is COPC/LAZ
```

Why not restrict collections?

Because the relevant NMT collection changes geographically. A hardcoded value such as `mhm-62_3` is area-specific.

Possible future optimization:

```text
GET /collections
→ cache all collection IDs
→ build list of all collections starting with "mhm-"
→ search only mhm-* + dsm-skoglig-copc
```

But the simplest safe MVP is to search broadly and filter results.

## Latest logic for point clouds

The point cloud collection may return multiple items for the same tile, for example:

```text
25a012-628_38
20a012-628_38
```

Interpretation:

```text
628_38 = tile / area identifier
25a012 / 20a012 = survey series, production series or acquisition campaign
```

Functional rule:

```text
For normal use, select latest item per tile.
```

Selection priority:

1. Use real STAC temporal metadata when available:
   - `properties.datetime`
   - `properties.end_datetime`
   - `properties.start_datetime`
   - `properties.updated`
   - `properties.created`
2. Fallback: parse leading numeric prefix from item ID, e.g. `25...` newer than `20...`.
3. If uncertain, expose manual selection.

Default:

```text
latest only
```

Optional modes:

```text
latest only
oldest
all available series
manual selection
```

For change detection or time-series analysis, allow downloading all available point cloud series for the same tile.

## Safety limits

Small tiles and point clouds can produce many downloads. Always count candidates before downloading.

Suggested defaults:

```text
MAX_RASTER_DOWNLOADS = 80
MAX_POINTCLOUD_DOWNLOADS = 10
```

If candidate count exceeds limit:

```text
stop
show count
ask user to zoom in or increase limit
```

## Output structure

Suggested local output structure:

```text
lantmateriet_nmt_lidar_YYYYMMDD_HHMMSS/
  nmt_geotiff_tiles/
    *.tif
  lidar_copc_laz/
    *.copc.laz
  metadata/
    stac_response.json
    selected_items.json
    download_manifest.json
```

The metadata folder is important for reproducibility and debugging.

Suggested manifest fields:

```text
kind
item_id
collection
datetime
tile_key
asset_key
asset_type
title
href
local_path
download_status
```

## QGIS layer loading

GeoTIFF:

```text
QgsRasterLayer(path, name)
```

COPC LAZ:

```text
QgsPointCloudLayer(path, name, "pdal")
```

If QGIS cannot add the point cloud automatically, the file is still downloaded and can be added manually through:

```text
Layer → Add Layer → Add Point Cloud Layer
```

## Future GeoKombajn module structure

Possible structure:

```text
geokombajn/
  providers/
    lantmateriet_stac.py
  qgis_tools/
    extent.py
    layers.py
  download/
    auth.py
    downloader.py
  docs/
    lantmateriet_stac_notes.md
```

Core functions:

```python
get_canvas_bbox_4326()
get_roi_geometry_4326()
search_stac_bbox()
search_stac_intersects()
list_collections()
extract_assets()
is_nmt_collection()
select_latest_pointcloud_per_tile()
download_assets()
write_download_manifest()
add_geotiff_layers()
add_pointcloud_layers()
```

## MVP roadmap

### Step 1 – Script prototype

Status: tested and updated.

Capabilities:

```text
current QGIS view
basic auth
NMT GeoTIFF download from all mhm-* collections
LIDAR latest COPC LAZ download from dsm-skoglig-copc
metadata saved to JSON
add layers to QGIS
```

### Step 2 – Cleaner standalone Python module

Move logic from QGIS console script into reusable functions.

### Step 3 – Save metadata and manifests

Already started in the updated script:

```text
stac_response.json
selected_items.json
download_manifest.json
```

Later add CSV manifest if useful.

### Step 4 – ROI support

Add selected polygon support using `intersects`.

### Step 5 – QGIS plugin / GeoKombajn UI

Basic UI:

```text
Area:
  [x] Use current map view
  [ ] Use selected ROI

Products:
  [x] NMT GeoTIFF – smaller tiles, auto-detected mhm-*
  [ ] DTM COG – larger tile
  [ ] LIDAR latest COPC LAZ

Point cloud mode:
  [x] latest only
  [ ] all series
  [ ] manual choice

Output folder
Download
Add to QGIS
```

### Step 6 – Post-processing

Optional tools:

```text
merge NMT tiles
build VRT
clip NMT to ROI
reproject if needed
create hillshade
create slope
create DSM/DTM derivatives
```

### Step 7 – LIDAR processing

Optional tools:

```text
clip COPC/LAZ to ROI
convert COPC LAZ to LAZ/LAS if needed
generate DTM/DSM/CHM
thin/filter/classes
```

## Important implementation rules

```text
Use mhm-* as default raster collection rule.
Do not hardcode mhm-62_3.
Use latest dsm-skoglig-copc as default LIDAR source.
Never store credentials in code or repo.
Always transform spatial queries to EPSG:4326.
Always show candidate count before download.
Always keep safety limits.
Always save metadata/manifests for reproducibility.
```
