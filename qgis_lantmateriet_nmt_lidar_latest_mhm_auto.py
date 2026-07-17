import os
import re
import json
import base64
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime

from qgis.core import (
    QgsProject,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsVectorLayer,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsField,
    QgsRasterLayer,
    QgsPointCloudLayer,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtWidgets import QInputDialog, QLineEdit

# ============================================================
# LANTMÄTERIET HÖJD STAC: CURRENT QGIS VIEW -> NMT + LIDAR
# ============================================================
#
# Downloads for current QGIS map view:
# 1. NMT / Markhöjdmodell GeoTIFF tiles from all mhm-* collections
# 2. LIDAR point cloud as latest COPC LAZ from dsm-skoglig-copc
#
# Important:
# - NMT collections are spatially split: mhm-61_3, mhm-61_4, mhm-62_3, mhm-64_6 etc.
# - Do NOT hardcode only mhm-62_3.
# - Script searches all collections returned by STAC for the current view,
#   then filters NMT collections by prefix "mhm-".
#
# Authentication:
# - Basic Auth via pop-up login/password.
# - Do NOT paste credentials into the script.
#
# Notes:
# - STAC spatial search uses EPSG:4326 bbox.
# - QGIS view can be in any CRS; script transforms the canvas extent.
# - Point cloud "latest" is selected per tile.
# ============================================================

STAC_ROOT = "https://api.lantmateriet.se/stac-hojd/v1"
SEARCH_URL = STAC_ROOT + "/search"

# Do not restrict STAC search to a single mhm-* collection.
# We search all and filter after the response.
COLLECTIONS = None

# NMT / Markhöjdmodell collections can vary spatially:
# mhm-61_3, mhm-61_4, mhm-62_3, mhm-63_2, mhm-64_6 etc.
RASTER_COLLECTION_PREFIX = "mhm-"

# LIDAR / point cloud COPC LAZ
POINTCLOUD_COLLECTION = "dsm-skoglig-copc"

SEARCH_LIMIT = 300

# Safety limits
MAX_RASTER_DOWNLOADS = 80
MAX_POINTCLOUD_DOWNLOADS = 10

ADD_RASTERS_TO_QGIS = True
ADD_POINTCLOUDS_TO_QGIS = True
ADD_FOOTPRINTS_TO_QGIS = True

# Download only main data asset
WANTED_ASSET_KEYS = {"data"}

# Latest point cloud selection.
# True = select only latest item per tile.
# False = download all point cloud candidates, respecting MAX_POINTCLOUD_DOWNLOADS.
POINTCLOUD_LATEST_ONLY = True

# ============================================================
# BASIC AUTH
# ============================================================

username, ok_user = QInputDialog.getText(
    None,
    "Lantmäteriet Basic Auth",
    "Login / användarnamn:"
)

if not ok_user or not username.strip():
    raise Exception("Cancelled: no username.")

try:
    password_echo_mode = QLineEdit.EchoMode.Password
except AttributeError:
    password_echo_mode = 2

password, ok_pass = QInputDialog.getText(
    None,
    "Lantmäteriet Basic Auth",
    "Password / lösenord:",
    password_echo_mode
)

if not ok_pass or not password:
    raise Exception("Cancelled: no password.")

auth_raw = f"{username.strip()}:{password}".encode("utf-8")
auth_header = "Basic " + base64.b64encode(auth_raw).decode("ascii")

HEADERS = {
    "Authorization": auth_header,
    "Accept": "application/geo+json, application/json",
    "User-Agent": "QGIS Python Console / Lantmateriet STAC NMT LIDAR download"
}

DOWNLOAD_HEADERS = {
    "Authorization": auth_header,
    "User-Agent": "QGIS Python Console / Lantmateriet STAC NMT LIDAR download"
}

# ============================================================
# OUTPUT FOLDER
# ============================================================

project_home = QgsProject.instance().homePath()

if project_home:
    base_dir = Path(project_home)
else:
    base_dir = Path.home() / "Downloads"

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
OUT_DIR = base_dir / f"lantmateriet_nmt_lidar_{timestamp}"
RASTER_DIR = OUT_DIR / "nmt_geotiff_tiles"
POINTCLOUD_DIR = OUT_DIR / "lidar_copc_laz"
METADATA_DIR = OUT_DIR / "metadata"

RASTER_DIR.mkdir(parents=True, exist_ok=True)
POINTCLOUD_DIR.mkdir(parents=True, exist_ok=True)
METADATA_DIR.mkdir(parents=True, exist_ok=True)

print("Output folder:")
print(OUT_DIR)

# ============================================================
# HELPERS
# ============================================================

def get_canvas_bbox_4326():
    canvas = iface.mapCanvas()
    extent = canvas.extent()
    source_crs = canvas.mapSettings().destinationCrs()
    target_crs = QgsCoordinateReferenceSystem("EPSG:4326")

    transform = QgsCoordinateTransform(
        source_crs,
        target_crs,
        QgsProject.instance()
    )

    extent_4326 = transform.transformBoundingBox(extent)

    bbox = [
        extent_4326.xMinimum(),
        extent_4326.yMinimum(),
        extent_4326.xMaximum(),
        extent_4326.yMaximum(),
    ]

    return bbox, source_crs.authid()


def post_json(url, payload, timeout=90):
    data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={
            **HEADERS,
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
        return json.loads(raw)


def safe_filename(value):
    value = urllib.parse.unquote(str(value))
    value = re.sub(r"[^A-Za-z0-9ÅÄÖåäö._-]+", "_", value)
    value = value.strip("._-")
    return value or "download"


def filename_from_href(href, item_id, asset_key, title=None):
    parsed = urllib.parse.urlparse(href)
    path_name = Path(parsed.path).name

    # Prefer URL path filename because it usually contains correct extension.
    if path_name and "." in path_name:
        name = path_name
    elif title and "." in Path(str(title)).name:
        name = title
    elif title:
        suffix = Path(path_name).suffix if path_name else ""
        name = f"{title}{suffix}" if suffix else title
    else:
        name = f"{item_id}_{asset_key}"

    return safe_filename(name)


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def add_bbox_footprints_layer(items):
    if not ADD_FOOTPRINTS_TO_QGIS:
        return

    layer = QgsVectorLayer("Polygon?crs=EPSG:4326", "LM STAC NMT + LIDAR footprints", "memory")
    provider = layer.dataProvider()

    provider.addAttributes([
        QgsField("item_id", QVariant.String),
        QgsField("collection", QVariant.String),
        QgsField("assets", QVariant.Int),
        QgsField("dt", QVariant.String),
        QgsField("selected", QVariant.String),
    ])
    layer.updateFields()

    features = []

    for item in items:
        bbox = item.get("bbox")
        if not bbox or len(bbox) < 4:
            continue

        minx, miny, maxx, maxy = bbox[:4]

        geom = QgsGeometry.fromPolygonXY([[
            QgsPointXY(minx, miny),
            QgsPointXY(maxx, miny),
            QgsPointXY(maxx, maxy),
            QgsPointXY(minx, maxy),
            QgsPointXY(minx, miny),
        ]])

        props = item.get("properties", {})
        dt = (
            props.get("datetime")
            or props.get("end_datetime")
            or props.get("start_datetime")
            or props.get("updated")
            or props.get("created")
            or ""
        )

        selected = str(item.get("_geokombajn_selected", ""))

        feat = QgsFeature(layer.fields())
        feat.setGeometry(geom)
        feat.setAttributes([
            item.get("id", ""),
            item.get("collection", ""),
            len(item.get("assets", {})),
            dt,
            selected,
        ])
        features.append(feat)

    provider.addFeatures(features)
    layer.updateExtents()
    QgsProject.instance().addMapLayer(layer)

    print(f"Added footprint layer with {len(features)} features.")


def parse_datetime_value(value):
    if not value:
        return None

    if not isinstance(value, str):
        value = str(value)

    value = value.strip()
    value = value.replace("Z", "+00:00")

    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None


def pointcloud_tile_key(item):
    item_id = str(item.get("id", ""))

    # Example: 25a012-628_38 -> tile key 628_38
    if "-" in item_id:
        return item_id.split("-")[-1]

    # Fallback to bbox if no clear tile code exists.
    bbox = item.get("bbox")
    if bbox:
        return "_".join(str(round(v, 5)) for v in bbox[:4])

    return item_id


def pointcloud_sort_key(item):
    props = item.get("properties", {})
    item_id = str(item.get("id", ""))

    # Prefer real temporal metadata if present.
    for key in ["datetime", "end_datetime", "start_datetime", "updated", "created"]:
        dt = parse_datetime_value(props.get(key))
        if dt:
            return (1000, dt.timestamp(), item_id)

    # Fallback: infer from leading two digits in IDs like 25a012-628_38.
    # This is not official metadata, but works as a practical fallback if STAC datetime is missing.
    match = re.match(r"^(\d{2})", item_id)
    if match:
        year2 = int(match.group(1))
        return (500, 2000 + year2, item_id)

    return (0, 0, item_id)


def select_latest_pointcloud_items(pointcloud_items):
    grouped = {}

    for item in pointcloud_items:
        key = pointcloud_tile_key(item)
        grouped.setdefault(key, []).append(item)

    selected = []
    skipped = []

    for key, group in grouped.items():
        group_sorted = sorted(group, key=pointcloud_sort_key, reverse=True)
        latest = group_sorted[0]
        latest["_geokombajn_selected"] = "latest_pointcloud"
        selected.append(latest)

        for old_item in group_sorted[1:]:
            old_item["_geokombajn_selected"] = "older_pointcloud_skipped"
            skipped.append(old_item)

    print("")
    print("Point cloud latest selection:")
    print(f" - tile groups: {len(grouped)}")
    print(f" - selected latest: {len(selected)}")
    print(f" - skipped older/extra: {len(skipped)}")

    for item in selected:
        print(f"   SELECTED: {item.get('id')} | key={pointcloud_tile_key(item)} | sort={pointcloud_sort_key(item)}")

    for item in skipped:
        print(f"   SKIPPED:  {item.get('id')} | key={pointcloud_tile_key(item)} | sort={pointcloud_sort_key(item)}")

    return selected


def is_raster_collection(collection):
    return str(collection).startswith(RASTER_COLLECTION_PREFIX)


def classify_candidate(item, asset_key, asset):
    collection = item.get("collection", "")
    href = asset.get("href", "")
    media_type = (asset.get("type") or "").lower()
    href_lower = href.lower()

    if asset_key not in WANTED_ASSET_KEYS:
        return None

    if not href.startswith("http"):
        return None

    if is_raster_collection(collection):
        if (
            href_lower.endswith(".tif")
            or href_lower.endswith(".tiff")
            or "tiff" in media_type
            or "geotiff" in media_type
        ):
            return "raster"

    if collection == POINTCLOUD_COLLECTION:
        if (
            href_lower.endswith(".laz")
            or href_lower.endswith(".las")
            or "laszip" in media_type
            or "copc" in media_type
        ):
            return "pointcloud"

    return None


def collect_download_candidates(items):
    raster_candidates = []
    pointcloud_candidates = []

    for item in items:
        item_id = item.get("id", "unknown_item")
        collection = item.get("collection", "")
        assets = item.get("assets", {})

        for asset_key, asset in assets.items():
            kind = classify_candidate(item, asset_key, asset)

            if not kind:
                continue

            candidate = {
                "kind": kind,
                "item_id": item_id,
                "collection": collection,
                "asset_key": asset_key,
                "href": asset.get("href", ""),
                "type": asset.get("type", ""),
                "title": asset.get("title", ""),
                "datetime": (
                    item.get("properties", {}).get("datetime")
                    or item.get("properties", {}).get("end_datetime")
                    or item.get("properties", {}).get("start_datetime")
                    or item.get("properties", {}).get("updated")
                    or item.get("properties", {}).get("created")
                    or ""
                ),
                "tile_key": pointcloud_tile_key(item) if kind == "pointcloud" else "",
            }

            if kind == "raster":
                raster_candidates.append(candidate)
            elif kind == "pointcloud":
                pointcloud_candidates.append(candidate)

    return raster_candidates, pointcloud_candidates


def download_file(href, out_path, timeout=1800):
    req = urllib.request.Request(
        href,
        headers=DOWNLOAD_HEADERS,
        method="GET"
    )

    with urllib.request.urlopen(req, timeout=timeout) as response:
        total = response.headers.get("Content-Length")
        total = int(total) if total and total.isdigit() else None

        downloaded = 0

        with open(out_path, "wb") as f:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break

                f.write(chunk)
                downloaded += len(chunk)

                if total:
                    pct = downloaded / total * 100
                    print(f"  {out_path.name}: {pct:.1f}%")
                else:
                    print(f"  {out_path.name}: {downloaded / (1024 * 1024):.1f} MB")

    return out_path


def add_rasters(paths):
    if not ADD_RASTERS_TO_QGIS:
        return

    for p in paths:
        p = Path(p)

        if p.suffix.lower() not in (".tif", ".tiff", ".asc"):
            continue

        layer = QgsRasterLayer(str(p), p.stem)

        if layer.isValid():
            QgsProject.instance().addMapLayer(layer)
            print(f"Added raster to QGIS: {p.name}")
        else:
            print(f"Raster not valid / not added: {p}")


def add_pointclouds(paths):
    if not ADD_POINTCLOUDS_TO_QGIS:
        return

    for p in paths:
        p = Path(p)

        if p.suffix.lower() not in (".laz", ".las"):
            continue

        print("")
        print(f"Trying to add point cloud to QGIS: {p.name}")

        try:
            layer = QgsPointCloudLayer(str(p), p.stem, "pdal")

            if layer.isValid():
                QgsProject.instance().addMapLayer(layer)
                print(f"Added point cloud to QGIS: {p.name}")
            else:
                print(f"Point cloud layer not valid / not added: {p}")
                print("File was downloaded. Try adding it manually as a Point Cloud layer.")

        except Exception as e:
            print(f"Could not add point cloud layer: {p}")
            print(e)
            print("File was downloaded. Try adding it manually as a Point Cloud layer.")


def write_manifest(candidates, downloaded_map, output_path):
    rows = []

    for c in candidates:
        href = c["href"]
        local_path = downloaded_map.get(href, "")

        rows.append({
            "kind": c.get("kind", ""),
            "item_id": c.get("item_id", ""),
            "collection": c.get("collection", ""),
            "datetime": c.get("datetime", ""),
            "tile_key": c.get("tile_key", ""),
            "asset_key": c.get("asset_key", ""),
            "asset_type": c.get("type", ""),
            "title": c.get("title", ""),
            "href": href,
            "local_path": str(local_path) if local_path else "",
            "download_status": "downloaded" if local_path else "not_downloaded_or_failed",
        })

    save_json(output_path, rows)


def download_candidates(candidates, out_dir, max_downloads, label):
    downloaded_paths = []
    downloaded_map = {}
    used_names = set()

    print("")
    print(f"{label}: {len(candidates)} candidate(s)")

    for i, c in enumerate(candidates, start=1):
        print(f"{i}. item={c['item_id']} | collection={c['collection']} | asset={c['asset_key']} | type={c['type']} | title={c['title']} | dt={c.get('datetime', '')}")
        print(f"   {c['href']}")

    if not candidates:
        print(f"No {label.lower()} candidates found.")
        return downloaded_paths, downloaded_map

    if len(candidates) > max_downloads:
        print("")
        print(f"STOP: Found {len(candidates)} {label.lower()} candidates, more than safety limit {max_downloads}.")
        print("Zoom in or increase the limit at the top of the script.")
        return downloaded_paths, downloaded_map

    print("")
    print(f"Downloading {label.lower()}...")

    for c in candidates:
        href = c["href"]
        filename = filename_from_href(href, c["item_id"], c["asset_key"], c.get("title"))

        if filename in used_names:
            filename = safe_filename(f"{c['item_id']}_{c['asset_key']}_{filename}")

        used_names.add(filename)
        out_path = out_dir / filename

        print("")
        print(f"Downloading: {filename}")
        print(href)

        try:
            download_file(href, out_path)
            downloaded_paths.append(out_path)
            downloaded_map[href] = out_path
            print(f"OK: {out_path}")
        except Exception as e:
            print(f"ERROR downloading {href}")
            print(e)

    return downloaded_paths, downloaded_map


# ============================================================
# MAIN
# ============================================================

bbox_4326, map_crs = get_canvas_bbox_4326()

print("")
print("Map CRS:", map_crs)
print("Current view bbox in EPSG:4326:")
print(bbox_4326)

payload = {
    "bbox": bbox_4326,
    "limit": SEARCH_LIMIT,
}

if COLLECTIONS:
    payload["collections"] = COLLECTIONS

print("")
print("Searching STAC...")
print(json.dumps(payload, indent=2))

try:
    response = post_json(SEARCH_URL, payload)
except Exception as e:
    print("ERROR during STAC search:")
    print(e)
    raise

items = response.get("features", [])

save_json(METADATA_DIR / "stac_response.json", response)

print("")
print(f"Found STAC items: {len(items)}")

if not items:
    print("No items found. Zoom to a smaller/different area or check if the view is inside Sweden.")
else:
    collections_found = sorted(set(i.get("collection", "") for i in items))

    print("")
    print("Collections found:")
    for c in collections_found:
        print(" -", c)

    print("")
    print("Items:")
    for i, item in enumerate(items, start=1):
        props = item.get("properties", {})
        dt = (
            props.get("datetime")
            or props.get("end_datetime")
            or props.get("start_datetime")
            or props.get("updated")
            or props.get("created")
            or ""
        )
        print(f"{i}. {item.get('id')} | collection={item.get('collection')} | dt={dt} | assets={list(item.get('assets', {}).keys())}")

    raster_items = [item for item in items if is_raster_collection(item.get("collection", ""))]
    pointcloud_items = [item for item in items if item.get("collection") == POINTCLOUD_COLLECTION]

    if POINTCLOUD_LATEST_ONLY:
        pointcloud_items = select_latest_pointcloud_items(pointcloud_items)

    for item in raster_items:
        item["_geokombajn_selected"] = "nmt_raster"

    selected_items = raster_items + pointcloud_items

    save_json(METADATA_DIR / "selected_items.json", {
        "bbox_4326": bbox_4326,
        "map_crs": map_crs,
        "raster_collection_prefix": RASTER_COLLECTION_PREFIX,
        "pointcloud_collection": POINTCLOUD_COLLECTION,
        "pointcloud_latest_only": POINTCLOUD_LATEST_ONLY,
        "selected_items": selected_items,
    })

    add_bbox_footprints_layer(items)

    raster_candidates, pointcloud_candidates = collect_download_candidates(selected_items)

    raster_paths, raster_downloaded_map = download_candidates(
        raster_candidates,
        RASTER_DIR,
        MAX_RASTER_DOWNLOADS,
        "NMT GeoTIFF raster tiles"
    )

    pointcloud_paths, pointcloud_downloaded_map = download_candidates(
        pointcloud_candidates,
        POINTCLOUD_DIR,
        MAX_POINTCLOUD_DOWNLOADS,
        "Latest LIDAR COPC point clouds"
    )

    write_manifest(
        raster_candidates + pointcloud_candidates,
        {**raster_downloaded_map, **pointcloud_downloaded_map},
        METADATA_DIR / "download_manifest.json"
    )

    print("")
    print("Downloaded NMT GeoTIFF files:")
    for p in raster_paths:
        print(" -", p)

    print("")
    print("Downloaded LIDAR point cloud files:")
    for p in pointcloud_paths:
        print(" -", p)

    add_rasters(raster_paths)
    add_pointclouds(pointcloud_paths)

    print("")
    print("DONE.")
    print("Output folder:")
    print(OUT_DIR)
    print("Metadata folder:")
    print(METADATA_DIR)
