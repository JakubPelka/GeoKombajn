# GeoKombajn
Processing set instead of FME
GeoKombajn

GeoKombajn is an experimental AOI-based GIS processing pipeline.

The idea is to build a local/server-side “mini-FME-like” workflow where Python does the orchestration, while specialized GIS tools do the actual processing.

Python = workflow control, validation, logging, reports, packaging
GDAL / OGR = raster/vector preprocessing
SAGA GIS = terrain and hydrological analysis
GWB = landscape pattern analysis
Julia / Omniscape = connectivity modelling
QGIS / HNAT = habitat network analysis
Artportalen / Artfakta scripts = species observations and conservation status

The project is currently at the concept / roadmap stage, with one working QGIS
Python Console experiment for Lantmateriet height data.

## Current working experiment

`qgis_lantmateriet_nmt_lidar_latest_mhm_auto.py` searches the current QGIS map
view through the Lantmateriet height-data STAC API, discovers the geographically
relevant `mhm-*` NMT collections, downloads GeoTIFF height tiles and optionally
the latest `dsm-skoglig-copc` point cloud tiles, then adds the results to QGIS.
Credentials are requested interactively and must never be stored in the script
or repository. The implementation is an exploratory console script, not yet a
stable GeoKombajn module or plugin.

See `geokombajn_lantmateriet_stac_insights_updated.md` for the confirmed product,
authentication, collection-selection and safety findings.

⸻

Main concept

The system should start from one selected area:

AOI / clip område

and automatically prepare a GIS starter package:

AOI
  ↓
download or import base data
  ↓
clip and harmonize data
  ↓
run selected analyses
  ↓
generate report
  ↓
create final ZIP package

The long-term goal is to create a repeatable, documented and modular processing workflow for ecological, landscape and geodata analysis.

⸻

Core principle

GeoKombajn should not try to replace GDAL, SAGA, GWB, Julia or QGIS.

Instead, it should control them.

Python:
  - reads configuration
  - creates project folders
  - validates inputs
  - calls external tools
  - checks results
  - logs every step
  - creates reports
  - packages outputs
External tools:
  - perform actual geoprocessing
  - run raster/vector operations
  - calculate terrain metrics
  - run landscape analysis
  - run connectivity models

⸻

Target use case

A typical first use case:

User provides an AOI
  ↓
GeoKombajn prepares data from Lantmäteriet, NMD and Artportalen
  ↓
GeoKombajn clips and harmonizes all datasets
  ↓
GeoKombajn prepares inputs for GWB, SAGA, HNAT and Julia
  ↓
GeoKombajn runs selected analyses
  ↓
GeoKombajn creates a starter package with data, reports and logs

⸻

Starter package scope

Initial planned package:

1. Lantmäteriet data
    * download or local import
    * laser data
    * NMT / DEM / Markhöjdmodell
    * Topo10 / Topo50 vector data
    * roads for connectivity analysis
2. Artportalen observations
    * observations from selected AOI
    * last 15 years by default
    * enrichment with protection / conservation status
    * reuse logic from existing Artportalen / Artfakta script
3. Nationella Marktäckedata / NMD
    * download or local import
    * clip to AOI
    * prepare for GWB
    * prepare for HNAT
    * prepare for Julia / Omniscape
    * calculate area statistics and raster histogram
4. GWB / GuidosToolbox Workbench
    * Landskapsmosaik
    * MSPA
    * Proximity
    * GTN
5. HNAT
    * prepare NMD-based habitat input
    * optionally run HNAT later
    * first version may only prepare data for manual QGIS/HNAT workflow
6. SAGA GIS
    * DEM/NMT-based terrain analysis
    * TWI
    * closed depressions
    * flow accumulation
    * hillshade
7. Julia / Omniscape
    * NMD-based resistance modelling
    * two road variants:
        * neutral roads
        * roads as resistance / barriers
    * comparison raster showing road effect
8. Reports and packaging
    * NMD histogram
    * species summary
    * data manifest
    * processing log
    * HTML / Markdown report
    * final ZIP package

⸻

Workflow overview

01_AOI
  ↓
02_LANTMATERIET_BASE_DATA
  ├── NMT / DEM / Markhöjdmodell
  ├── Topo10 / Topo50 roads
  └── Laserdata
  ↓
03_NMD_BASE_DATA
  ↓
04_ARTPORTALEN_OBSERVATIONS
  ↓
05_CLIP_AND_HARMONIZE
  ├── common CRS
  ├── common extent
  ├── raster alignment
  ├── NoData handling
  └── datatype / compression
  ↓
06_NMD_STATISTICS
  ↓
07_NMD_TO_GWB
  ↓
08_NMD_TO_HNAT
  ↓
09_NMT_TO_SAGA
  ↓
10_NMD_ROADS_TO_JULIA
  ↓
11_REPORT_AND_PACKAGE

⸻

Important dependency logic

Lantmäteriet data must be prepared before SAGA and Julia.

Lantmäteriet
  ├── NMT / DEM → SAGA GIS
  ├── Topo10 / Topo50 roads → Julia / Omniscape
  └── Laserdata → future LiDAR / FUSION / PDAL modules

NMD is used by several modules:

NMD
  ├── NMD statistics
  ├── GWB
  ├── HNAT
  └── Julia / Omniscape resistance raster

Artportalen can run in parallel after AOI is available:

AOI → Artportalen observations → status enrichment → species outputs

⸻

Module 01 — AOI / clip område

Purpose

The user provides one area of interest.

Possible input formats:

input/aoi.gpkg
input/aoi.geojson
input/aoi.shp

Validation

GeoKombajn should check:

- geometry exists
- geometry is polygon or multipolygon
- CRS is known
- geometry can be transformed to EPSG:3006
- geometry is valid
- AOI size is reasonable

Output

02_clipped/aoi_epsg3006.gpkg
00_config/aoi_bounds.json

⸻

Module 02 — Lantmäteriet base data

Purpose

Prepare base data from Lantmäteriet:

- NMT / DEM / Markhöjdmodell
- Topo10 / Topo50 vector data
- roads
- laser data

Modes

First version should support local mode:

lantmateriet:
  mode: local

Later versions may support API/STAC/download mode:

lantmateriet:
  mode: api

Local input examples

data/lantmateriet/dem/
data/lantmateriet/topo10/
data/lantmateriet/topo50/
data/lantmateriet/laserdata/

Processing

1. Find files intersecting AOI
2. Clip DEM to AOI
3. Extract road layers from Topo10 / Topo50
4. Clip roads to AOI
5. Optionally clip laser data
6. Create manifest

Output

01_raw/lantmateriet/
  dem/
  topo10/
  topo50/
  laserdata/
02_clipped/lantmateriet/
  dem_1m_clip.tif
  topo10_roads_clip.gpkg
  topo50_roads_clip.gpkg
  laser_clip.laz
00_config/
  lantmateriet_manifest.csv

⸻

Module 03 — NMD base data

Purpose

Prepare Nationella Marktäckedata for all downstream modules.

Input

NMD base layer
optional NMD additional layers:
  - object height
  - tree cover
  - wetland-related layers
  - forest-related layers
  - productivity

Processing

1. Load NMD
2. Clip to AOI
3. Align raster to target grid
4. Preserve class values
5. Prepare standardized output for other modules

Output

02_clipped/nmd/
  nmd_base_clip.tif
  nmd_object_height_clip.tif
  nmd_tree_cover_clip.tif
00_config/
  nmd_manifest.csv

⸻

Module 04 — Artportalen observations

Purpose

Fetch species observations from the AOI for the last 15 years and enrich them with conservation/protection status.

Default logic

artportalen:
  enabled: true
  years_back: 15
  enrich_status: true

Planned processing

1. Use AOI geometry
2. Query Artportalen / SLU Artdatabanken API
3. Download observations
4. Normalize species/taxon fields
5. Enrich with status fields from existing script
6. Export full and filtered outputs

Important fields

taxon_id
scientific_name
swedish_name
date
observer
locality
accuracy
dataset
redlist_category
protected_status
natura2000_species
artskyddsförordningen
typical_species
habitat_notes

Output

04_analysis/species/
  observations_raw.json
  observations_raw.csv
  observations_raw.gpkg
  observations_with_status.xlsx
  observations_with_status.gpkg
  observations_protected_only.gpkg
  species_summary.csv

⸻

Module 05 — Clip and harmonize

Purpose

Create a consistent working dataset from all base data.

Processing

- clip raster
- clip vector
- reproject to EPSG:3006
- align raster grid
- set NoData
- set datatype
- compress GeoTIFF
- build overviews
- validate vector geometry

Default resolutions

resolution:
  nmd_native: 10
  dem_native: 1
  dem_saga: 5
  julia: 10
  gwb: 10

Output

03_prepared/base/
  dem_analysis_1m.tif
  dem_analysis_2m.tif
  dem_analysis_5m.tif
  nmd_10m_aligned.tif
  roads_clip.gpkg
  roads_buffered.gpkg

⸻

Module 06 — NMD statistics / raster histogram

Purpose

Create a quick report showing land-cover composition inside the AOI.

Analysis

- pixel count per class
- area in m²
- area in hectares
- percentage of AOI
- histogram chart
- class summary table

Output

04_analysis/nmd_statistics/
  nmd_histogram.csv
  nmd_histogram.xlsx
  nmd_histogram.png
  nmd_statistics_report.md
  nmd_statistics_report.html

Example output table

class_code | class_name | pixel_count | area_m2 | area_ha | percent

This should be one of the first stable modules because it is simple, useful and easy to verify.

⸻

Module 07 — NMD to GWB

Purpose

Prepare and run GWB / GuidosToolbox Workbench analyses.

Planned analyses:

- Landskapsmosaik
- MSPA
- Proximity
- GTN

Input

03_prepared/base/nmd_10m_aligned.tif

Reclassification profiles

The system should support more than one profile.

Possible profiles:

forest_core
wetland_network
open_landscape
bat_foraging
amphibian_landscape
general_green_structure

Output

03_prepared/gwb/
  nmd_forest_binary.tif
  nmd_wetland_binary.tif
  nmd_openland_binary.tif
04_analysis/gwb/
  mspa_forest.tif
  landscape_mosaic_forest.tif
  proximity_forest.tif
  gtn_forest.tif
  gwb_log.txt

Notes

GWB should be treated as a command-line processing backend.
Python should prepare input rasters, run GWB commands, check outputs and collect logs.

⸻

Module 08 — NMD to HNAT

Purpose

Prepare NMD-based habitat inputs for HNAT.

First implementation mode

hnat:
  mode: prepare_only

This means GeoKombajn prepares input data, but HNAT may initially be run manually in QGIS.

Later possible mode

hnat:
  mode: qgis_process

Output for prepare-only mode

03_prepared/hnat/
  hnat_biotope_map.tif
  hnat_habitat_classes.csv
  hnat_species_parameters_template.xlsx
  hnat_notes.md

Possible output for automated run

04_analysis/hnat/
  habitat_network.gpkg
  patches.gpkg
  links.gpkg
  hnat_log.txt

Notes

HNAT automation should not block early development.
The first useful version can simply prepare correct input data.

⸻

Module 09 — NMT / DEM to SAGA GIS

Purpose

Use NMT/DEM from Lantmäteriet to create terrain and hydrological derivatives.

Planned outputs

- TWI
- closed depressions
- flow accumulation
- hillshade

Input

03_prepared/base/dem_analysis_5m.tif

Processing

DEM
  ↓
sink filling / preprocessing
  ↓
slope
  ↓
flow accumulation
  ↓
TWI
  ↓
closed depressions
  ↓
hillshade

Output

04_analysis/saga_dem/
  dem_used_for_saga.tif
  slope.tif
  flow_accumulation.tif
  twi.tif
  closed_depressions.tif
  hillshade.tif
  saga_log.txt

Configuration

saga_dem:
  enabled: true
  analysis_resolution_m: 5
  outputs:
    - twi
    - closed_depressions
    - flow_accumulation
    - hillshade

Notes

For large AOIs, 1 m DEM may be too heavy for hydrological analysis.
Default processing resolution should therefore be configurable.

⸻

Module 10 — NMD and roads to Julia / Omniscape

Purpose

Run connectivity modelling with two road variants.

Variants

A: neutral roads
B: roads as resistance / barriers

Input

03_prepared/base/nmd_10m_aligned.tif
03_prepared/base/roads_clip.gpkg
03_prepared/base/roads_buffered.gpkg

Variant A — neutral roads

NMD → resistance raster
roads ignored or treated as neutral

Output:

03_prepared/julia/
  resistance_neutral_roads.tif
  source_strength.tif
  omniscape_neutral.ini

Variant B — roads as resistance

NMD → base resistance
roads → buffer by road class
roads buffer → rasterize
combine NMD resistance + road resistance

Output:

03_prepared/julia/
  roads_resistance_10m.tif
  resistance_roads_as_barriers.tif
  source_strength.tif
  omniscape_roads.ini

Final analysis output

04_analysis/julia_connectivity/
  current_neutral_roads.tif
  current_roads_as_barriers.tif
  normalized_current_neutral.tif
  normalized_current_roads.tif
  difference_roads_effect.tif
  omniscape_neutral_log.txt
  omniscape_roads_log.txt

Difference raster

The system should automatically create:

current_roads_as_barriers - current_neutral_roads

This raster can show where roads have the strongest potential effect on landscape connectivity.

Configuration

julia_connectivity:
  enabled: true
  julia_threads: auto
  radius: 100
  block_size: 5
  variants:
    - neutral_roads
    - roads_as_resistance
  resistance_profile: bat_default

⸻

Module 11 — Report and package

Purpose

Create a final starter package with data, outputs, logs and documentation.

Final output structure

05_outputs/
  geopackage/
    starter_pack_layers.gpkg
  geotiff/
    nmd_clip.tif
    dem_clip.tif
    twi.tif
    hillshade.tif
    mspa_forest.tif
    current_roads.tif
  csv/
    nmd_histogram.csv
    species_summary.csv
    processing_manifest.csv
  xlsx/
    observations_with_status.xlsx
    nmd_histogram.xlsx
  maps/
    overview_map.png
    nmd_histogram.png
    hillshade_preview.png
    current_difference_preview.png
  report/
    starter_pack_report.md
    starter_pack_report.html
starter_pack_project.zip

Report content

The report should include:

1. AOI summary
2. List of used datasets
3. Data versions
4. Tool versions
5. NMD statistics
6. Species observations summary
7. GWB results
8. SAGA results
9. Julia / Omniscape results
10. Warnings and errors
11. List of modules not run and why

⸻

Proposed repository structure

GeoKombajn/
  README.md
  LICENSE
  .gitignore
  configs/
    starter_pack.yaml
  input/
    README.md
    aoi.gpkg
  src/
    geokombajn/
      __init__.py
      main.py
      config.py
      logging_utils.py
      paths.py
      validation.py
      modules/
        __init__.py
        aoi.py
        lantmateriet.py
        nmd.py
        artportalen.py
        clip.py
        nmd_statistics.py
        gwb.py
        hnat.py
        saga_dem.py
        roads.py
        julia_connectivity.py
        report.py
        package.py
      tools/
        __init__.py
        gdal_runner.py
        saga_runner.py
        gwb_runner.py
        julia_runner.py
        qgis_runner.py
  workspace/
    README.md
  outputs/
    README.md
  logs/
    README.md
  docs/
    architecture.md
    roadmap.md
    data_sources.md
    processing_notes.md

⸻

Example configuration

project:
  name: allarp_starter_pack
  crs: EPSG:3006
  aoi: input/aoi.gpkg
  output_root: workspace
runtime:
  overwrite: false
  keep_intermediate: true
  log_level: INFO
data_sources:
  lantmateriet:
    enabled: true
    mode: local
    dem:
      enabled: true
      path: data/lantmateriet/dem/
    topo10:
      enabled: true
      path: data/lantmateriet/topo10/
    topo50:
      enabled: true
      path: data/lantmateriet/topo50/
    laserdata:
      enabled: false
      path: data/lantmateriet/laserdata/
  nmd:
    enabled: true
    mode: local
    version: NMD2023_v2
    base_layer: data/nmd/NMD2023_bas.tif
  artportalen:
    enabled: true
    years_back: 15
    enrich_status: true
preprocessing:
  target_crs: EPSG:3006
  nmd_resolution_m: 10
  dem_saga_resolution_m: 5
  julia_resolution_m: 10
  compression: LZW
modules:
  nmd_statistics:
    enabled: true
  gwb:
    enabled: true
    profiles:
      - forest
      - wetland
    analyses:
      - landscape_mosaic
      - mspa
      - proximity
      - gtn
  hnat:
    enabled: true
    mode: prepare_only
  saga_dem:
    enabled: true
    outputs:
      - twi
      - closed_depressions
      - flow_accumulation
      - hillshade
  julia_connectivity:
    enabled: true
    variants:
      - neutral_roads
      - roads_as_resistance
    radius: 100
    block_size: 5
    resistance_profile: bat_default
outputs:
  make_html_report: true
  make_markdown_report: true
  make_zip: true

⸻

Planned command-line usage

Future example:

python -m geokombajn --config configs/starter_pack.yaml

Possible later options:

python -m geokombajn --config configs/starter_pack.yaml --only nmd_statistics
python -m geokombajn --config configs/starter_pack.yaml --skip artportalen
python -m geokombajn --config configs/starter_pack.yaml --resume
python -m geokombajn --config configs/starter_pack.yaml --make-zip

⸻

Roadmap

v0.1 — Project skeleton

Goal: create a stable base structure.

Planned:

- repository structure
- config file
- logging
- workspace creation
- AOI validation
- basic manifest files

Status:

planned

⸻

v0.2 — Local Lantmäteriet import

Goal: import already downloaded local data.

Planned:

- local DEM/NMT import
- local Topo10 / Topo50 import
- road layer extraction
- clipping to AOI
- manifest creation

Status:

planned

⸻

v0.3 — Local NMD import and statistics

Goal: create the first useful analytical output.

Planned:

- local NMD import
- clip to AOI
- raster histogram
- area statistics
- CSV/XLSX export
- simple report

Status:

planned

⸻

v0.4 — NMD reclassification and GWB preparation

Goal: prepare NMD for GWB.

Planned:

- reclassification profiles
- binary raster creation
- forest/wetland/open-land profiles
- prepared GWB input folder

Status:

planned

⸻

v0.5 — First GWB run

Goal: run the first external landscape analysis backend.

Planned:

- run GWB from Python
- MSPA
- Landscape Mosaic
- collect logs
- verify outputs

Status:

planned

⸻

v0.6 — SAGA DEM analysis

Goal: run terrain/hydrological analysis.

Planned:

- DEM resampling
- hillshade
- flow accumulation
- TWI
- closed depressions
- SAGA log collection

Status:

planned

⸻

v0.7 — Roads and Julia / Omniscape

Goal: build connectivity model variants.

Planned:

- prepare road buffers
- rasterize road resistance
- create neutral-roads variant
- create roads-as-resistance variant
- generate Omniscape INI files
- run Julia
- create difference raster

Status:

planned

⸻

v0.8 — Artportalen and conservation status

Goal: integrate species data.

Planned:

- query observations for AOI
- default time range: last 15 years
- export observations
- enrich with conservation/protection status
- create species summary

Status:

planned

⸻

v0.9 — HNAT prepare-only

Goal: prepare habitat input data for HNAT.

Planned:

- NMD to HNAT biotope raster
- habitat class table
- species parameter template
- notes for manual QGIS/HNAT use

Status:

planned

⸻

v1.0 — Starter package output

Goal: generate complete starter package.

Planned:

- standardized output folder
- GeoPackage outputs
- GeoTIFF outputs
- CSV/XLSX summaries
- PNG previews
- Markdown report
- HTML report
- ZIP package

Status:

planned

⸻

v1.1+ — API/download automation

Goal: reduce manual data preparation.

Planned:

- Lantmäteriet API/STAC support
- NMD download helper
- automatic tile discovery
- data source manifest
- local cache

Status:

future

⸻

v1.2+ — HNAT automation

Goal: test headless HNAT execution.

Planned:

- investigate QGIS Processing / qgis_process
- run HNAT without manual GUI steps
- collect outputs and logs

Status:

future / experimental

⸻

v1.3+ — LiDAR / FUSION / PDAL

Goal: process laser data.

Planned:

- LAZ/LAS clipping
- PDAL preprocessing
- optional FUSION workflow
- terrain/vegetation metrics
- canopy-related outputs

Status:

future

⸻

Technical assumptions

Initial development should avoid unnecessary complexity.

First assumptions:

- local data first
- API/download later
- EPSG:3006 as default CRS
- AOI as the central project object
- YAML config as project definition
- Python as orchestrator
- external tools as processing engines
- every step logs outputs and errors
- every run creates a reproducible project folder

⸻

Things not to do in the first version

- do not start with a web interface
- do not start with full API automation
- do not try to replace GIS tools with custom Python algorithms
- do not make one giant script
- do not hardcode local paths
- do not require all modules to run every time
- do not block development on HNAT automation

⸻

First realistic MVP

The first useful MVP should do this:

1. Read config
2. Validate AOI
3. Create workspace
4. Import local Lantmäteriet DEM and roads
5. Import local NMD
6. Clip DEM, roads and NMD to AOI
7. Create NMD histogram and area statistics
8. Prepare DEM for SAGA
9. Prepare roads for Julia
10. Prepare NMD for GWB
11. Create Markdown report
12. Save logs and manifest

This means the first MVP does not need to run every external analysis.
It only needs to create a clean, repeatable and useful project structure.

⸻

Long-term vision

GeoKombajn could become a modular GIS processing server for ecological and landscape analysis.

Possible future direction:

AOI-based processing
  +
repeatable workflows
  +
open-source GIS tools
  +
species data
  +
land-cover analysis
  +
terrain analysis
  +
connectivity modelling
  +
automatic reports

In practice, it should work as a local/server-side GIS assistant that creates a documented analytical starter package from one selected area.

⸻

Project status

Status: concept / roadmap
Repository: GeoKombajn
Main language: Python
Primary region/data context: Sweden
Default CRS: EPSG:3006
Development approach: modular, step-by-step, local data first
