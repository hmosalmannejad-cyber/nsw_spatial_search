# Spatial Portal Search - QGIS plugin
# Copyright (C) 2026 Hamid M.
# SPDX-License-Identifier: GPL-2.0-or-later

import json
import os
import tempfile
import urllib.parse
import zipfile

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsMapBoxGlStyleConversionContext,
    QgsMapBoxGlStyleConverter,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
    QgsVectorTileLayer,
    QgsMessageLog,
)
from qgis.PyQt.QtGui import QImage
from qgis.PyQt.QtWidgets import QInputDialog

from . import portal_client

_LOG_TAG = "Spatial Portal Search"


def _log(message):
    """Record a non-fatal problem in the QGIS Log Messages panel."""
    QgsMessageLog.logMessage(message, _LOG_TAG, Qgis.MessageLevel.Info)

VECTOR_TYPES = {"Feature Service", "Feature Layer", "Table"}
RASTER_TYPES = {"Map Service", "Image Service"}
VECTOR_TILE_TYPES = {"Vector Tile Service"}
DOWNLOAD_TYPES = {"GeoJSON", "KML", "CSV", "Shapefile", "File Geodatabase"}

WEBMAP_LAYER_TYPE_MAP = {
    "ArcGISFeatureLayer": "Feature Service",
    "ArcGISTiledMapServiceLayer": "Map Service",
    "ArcGISMapServiceLayer": "Map Service",
    "ArcGISImageServiceLayer": "Image Service",
    "VectorTileLayer": "Vector Tile Service",
    "WMS": "WMS",
    "WFS": "WFS",
}


def add_result_as_layer(result, parent_widget=None, portal_root=None):
    rtype = result.get("type", "")
    title = result.get("title") or "Layer"
    url = result.get("url") or ""

    if rtype in VECTOR_TYPES:
        if not url:
            return False, "This item has no service URL to add (it may be a map, app, or document)."
        return _add_arcgis_vector(url, title, parent_widget)
    if rtype in RASTER_TYPES:
        if not url:
            return False, "This item has no service URL to add (it may be a map, app, or document)."
        return _add_arcgis_raster(url, title)
    if rtype in VECTOR_TILE_TYPES:
        if not url:
            return False, "This item has no service URL to add (it may be a map, app, or document)."
        return _add_vector_tile(url, title, catalog_extent=result.get("extent"))
    if rtype == "WMS":
        if not url:
            return False, "This item has no service URL to add (it may be a map, app, or document)."
        return _add_wms(url, title, parent_widget)
    if rtype in ("WFS", "WFS Server"):
        if not url:
            return False, "This item has no service URL to add (it may be a map, app, or document)."
        return _add_wfs(url, title, parent_widget)
    if rtype == "Web Map":
        return _add_web_map(result, parent_widget, portal_root)
    if rtype == "Web Mapping Application":
        return _add_web_app(result, parent_widget, portal_root)
    if rtype in DOWNLOAD_TYPES:
        return _add_downloadable(rtype, result, title, portal_root)
    if rtype == "Scene Service":
        return False, "Scene (3D) services aren't supported by this plugin — open this item in a browser to view it in 3D."

    return False, f"'{rtype}' results can't be added directly yet. Try its Access API / Export Data link in a browser."


def _service_error_message(service_url):
    try:
        info = portal_client.get_service_info(service_url)
    except Exception:
        return None
    error = info.get("error")
    if isinstance(error, dict):
        return error.get("message") or "the service returned an error"
    return None


def _resolve_arcgis_layer_url(service_url, parent_widget=None):
    tail = service_url.rstrip("/").rsplit("/", 1)[-1]
    if tail.isdigit():
        return service_url

    try:
        info = portal_client.get_service_info(service_url)
    except Exception:
        return service_url

    layers = info.get("layers") or []
    if not layers:
        return service_url
    if len(layers) == 1:
        return f"{service_url.rstrip('/')}/{layers[0]['id']}"

    labels = [f"{layer['id']}: {layer.get('name', '')}" for layer in layers]
    choice, ok = QInputDialog.getItem(
        parent_widget, "Select layer", "This service has multiple layers:", labels, 0, False
    )
    if not ok:
        return None
    chosen_id = choice.split(":", 1)[0]
    return f"{service_url.rstrip('/')}/{chosen_id}"


def _add_arcgis_vector(service_url, title, parent_widget=None):
    error = _service_error_message(service_url)
    if error:
        return False, f"'{title}' can't be loaded — the service reported: {error}"
    layer_url = _resolve_arcgis_layer_url(service_url, parent_widget)
    if not layer_url:
        return False, "Cancelled."
    layer = QgsVectorLayer(f"url='{layer_url}'", title, "arcgisfeatureserver")
    if not layer.isValid():
        return False, f"Could not load '{title}' as a vector layer."
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}'."


def _fix_missing_extent(layer, service_url):
    extent = layer.extent()
    if not extent.isNull() and not extent.isEmpty():
        return

    try:
        info = portal_client.get_service_info(service_url)
    except Exception:
        return

    full = info.get("fullExtent") or info.get("initialExtent")
    if not full:
        return

    wkid = (full.get("spatialReference") or {}).get("latestWkid") or (full.get("spatialReference") or {}).get("wkid")
    if not wkid:
        return

    try:
        source_crs = QgsCoordinateReferenceSystem(f"EPSG:{wkid}")
        rect = QgsRectangle(full["xmin"], full["ymin"], full["xmax"], full["ymax"])
        if source_crs.isValid() and source_crs != layer.crs():
            transform = QgsCoordinateTransform(source_crs, layer.crs(), QgsProject.instance())
            rect = transform.transformBoundingBox(rect)
        layer.setExtent(rect)
    except Exception as exc:
        _log(f"Couldn't set the extent of '{layer.name()}' from the service metadata: {exc}")


def _apply_catalog_extent(layer, catalog_extent):
    if not catalog_extent or len(catalog_extent) != 2:
        return
    try:
        (xmin, ymin), (xmax, ymax) = catalog_extent
        source_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        rect = QgsRectangle(xmin, ymin, xmax, ymax)
        if source_crs.isValid() and source_crs != layer.crs():
            transform = QgsCoordinateTransform(source_crs, layer.crs(), QgsProject.instance())
            rect = transform.transformBoundingBox(rect)
        layer.setExtent(rect)
    except Exception as exc:
        _log(f"Couldn't set the extent of '{layer.name()}' from the catalog: {exc}")


def _add_arcgis_raster(service_url, title):
    error = _service_error_message(service_url)
    if error:
        return False, f"'{title}' can't be loaded — the service reported: {error}"
    layer = QgsRasterLayer(f"url='{service_url}'", title, "arcgismapserver")
    if not layer.isValid():
        return False, f"Could not load '{title}' as a raster layer."
    _fix_missing_extent(layer, service_url)
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}'."


def _build_style_context(style_json, style_url):
    context = QgsMapBoxGlStyleConversionContext()
    sprite_ref = style_json.get("sprite")
    if not sprite_ref:
        return context
    try:
        sprite_base = urllib.parse.urljoin(style_url, sprite_ref)
        definitions_raw = portal_client._fetch(sprite_base + ".json")
        image_raw = portal_client._fetch(sprite_base + ".png")
        image = QImage()
        image.loadFromData(image_raw)
        context.setSprites(image, definitions_raw.decode("utf-8"))
    except Exception as exc:
        _log(f"Couldn't load map icons (sprites) for the vector tile style: {exc}")
    return context


def _add_vector_tile(service_url, title, catalog_extent=None):
    base_url = service_url.rstrip("/")
    uri = f"type=xyz&serviceType=arcgis&url={base_url}&zmax=22&zmin=0"
    layer = QgsVectorTileLayer(uri, title)
    if not layer.isValid():
        return False, f"Could not load '{title}' as a vector tile layer."

    try:
        style_url = base_url + "/resources/styles/root.json"
        style_raw = portal_client._fetch(style_url)
        style_json = json.loads(style_raw.decode("utf-8"))
        context = _build_style_context(style_json, style_url)
        converter = QgsMapBoxGlStyleConverter()
        converter.convert(style_json, context)
        renderer = converter.renderer()
        if renderer:
            layer.setRenderer(renderer)
        labeling = converter.labeling()
        if labeling:
            layer.setLabeling(labeling)
            layer.setLabelsEnabled(True)
    except Exception as exc:
        _log(f"Couldn't apply the published style to '{title}'; using the default style: {exc}")

    # Vector tile services report their extent as the full tile-pyramid bounds
    # (effectively the whole world) rather than where their data actually is,
    # which makes "zoom to layer" useless. The catalog's own item extent is a
    # real bounding box, so prefer that when available.
    _apply_catalog_extent(layer, catalog_extent)

    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}'."


def _webmap_layer_entries(webmap_json):
    entries = list(webmap_json.get("operationalLayers") or [])
    entries.extend((webmap_json.get("baseMap") or {}).get("baseMapLayers") or [])
    return entries


def _resolve_vector_tile_service_url(style_url):
    try:
        raw = portal_client._fetch(style_url)
        style_json = json.loads(raw.decode("utf-8"))
    except Exception:
        return None

    source = next(iter((style_json.get("sources") or {}).values()), None)
    if not isinstance(source, dict):
        return None
    rel_url = source.get("url")
    if not rel_url:
        return None
    return urllib.parse.urljoin(style_url, rel_url)


def _infer_type_from_url(url):
    lowered = url.lower()
    if "featureserver" in lowered:
        return "Feature Service"
    if "imageserver" in lowered:
        return "Image Service"
    if "vectortileserver" in lowered:
        return "Vector Tile Service"
    if "mapserver" in lowered:
        return "Map Service"
    if lowered.endswith("wfsserver") or "/wfsserver" in lowered:
        return "WFS"
    if lowered.endswith("wmsserver") or "/wmsserver" in lowered:
        return "WMS"
    return None


def _synthetic_result_from_webmap_layer(layer):
    url = layer.get("url")

    # Esri's own layerType tag is the first choice, but web maps can use
    # layerType values we don't have a mapping for. Rather than silently
    # dropping the layer, fall back to guessing the type from the URL
    # itself — the same thing a person does manually with Add by URL,
    # which is why that path succeeds where search-driven add sometimes
    # didn't.
    our_type = WEBMAP_LAYER_TYPE_MAP.get(layer.get("layerType", ""))
    if not our_type and url:
        our_type = _infer_type_from_url(url)
    if not our_type:
        return None

    title = layer.get("title") or layer.get("id") or "Layer"
    if our_type == "Vector Tile Service" and not url:
        style_url = layer.get("styleUrl")
        if style_url:
            url = _resolve_vector_tile_service_url(style_url)
    if not url:
        return None

    return {"type": our_type, "url": url, "title": title}


def _add_from_webmap_json(webmap_json, parent_widget):
    choices = []
    for layer in _webmap_layer_entries(webmap_json):
        synthetic = _synthetic_result_from_webmap_layer(layer)
        if synthetic:
            choices.append(synthetic)

    if not choices:
        return False, "This web map has no layers this plugin knows how to add."

    if len(choices) == 1:
        chosen = choices[0]
    else:
        labels = [f"{c['title']} ({c['type']})" for c in choices]
        choice, ok = QInputDialog.getItem(
            parent_widget, "Select layer", "This web map has multiple layers:", labels, 0, False
        )
        if not ok:
            return False, "Cancelled."
        chosen = choices[labels.index(choice)]

    return add_result_as_layer(chosen, parent_widget=parent_widget)


def _add_web_map(result, parent_widget, portal_root):
    item_id = result.get("id")
    if not item_id or not portal_root:
        return False, "Can't resolve this web map without portal search context."
    try:
        webmap_json = portal_client.get_service_info(f"{portal_root}/content/items/{item_id}/data")
    except Exception as exc:
        return False, f"Could not read this web map's contents: {exc}"
    return _add_from_webmap_json(webmap_json, parent_widget)


def _add_web_app(result, parent_widget, portal_root):
    item_id = result.get("id")
    if not item_id or not portal_root:
        return False, "Can't resolve this app without portal search context."
    try:
        app_json = portal_client.get_service_info(f"{portal_root}/content/items/{item_id}/data")
    except Exception as exc:
        return False, f"Could not read this app's configuration: {exc}"

    values = app_json.get("values") or {}
    webmap_id = values.get("webmap") or values.get("webscene") or (app_json.get("map") or {}).get("itemId")
    if not webmap_id:
        return False, "This app's underlying web map couldn't be found automatically. Try opening it in a browser."

    try:
        webmap_json = portal_client.get_service_info(f"{portal_root}/content/items/{webmap_id}/data")
    except Exception as exc:
        return False, f"Could not read the app's web map: {exc}"
    return _add_from_webmap_json(webmap_json, parent_widget)


def _download_source_url(result, portal_root):
    url = result.get("url")
    if url:
        return url
    item_id = result.get("id")
    if item_id and portal_root:
        return f"{portal_root}/content/items/{item_id}/data"
    return None


def _add_ogr_direct(url, title):
    layer = QgsVectorLayer(url, title, "ogr")
    if not layer.isValid():
        return False, f"Could not load '{title}'."
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}'."


def _add_csv(url, title):
    try:
        raw = portal_client._fetch(url)
    except Exception as exc:
        return False, f"Could not download CSV: {exc}"

    tmp_dir = tempfile.mkdtemp(prefix="nsw_spatial_search_")
    csv_path = os.path.join(tmp_dir, "data.csv")
    with open(csv_path, "wb") as f:
        f.write(raw)

    first_line = raw.split(b"\n", 1)[0].decode("utf-8", errors="replace")
    headers = [h.strip() for h in first_line.split(",")]
    lower = {h.lower(): h for h in headers}
    x_field = next((lower[k] for k in ("longitude", "lon", "long", "x") if k in lower), None)
    y_field = next((lower[k] for k in ("latitude", "lat", "y") if k in lower), None)

    posix_path = csv_path.replace("\\", "/")
    if x_field and y_field:
        uri = f"file:///{posix_path}?type=csv&delimiter=,&xField={x_field}&yField={y_field}&crs=EPSG:4326"
    else:
        uri = f"file:///{posix_path}?type=csv&delimiter=,&geomType=none"

    layer = QgsVectorLayer(uri, title, "delimitedtext")
    if not layer.isValid():
        return False, f"Could not load '{title}' as CSV."
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}'."


def _add_zipped_ogr(url, title, inner_suffix):
    try:
        raw = portal_client._fetch(url)
    except Exception as exc:
        return False, f"Could not download '{title}': {exc}"

    tmp_dir = tempfile.mkdtemp(prefix="nsw_spatial_search_")
    zip_path = os.path.join(tmp_dir, "data.zip")
    with open(zip_path, "wb") as f:
        f.write(raw)

    try:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
    except Exception as exc:
        return False, f"Downloaded file for '{title}' isn't a valid zip: {exc}"

    if inner_suffix == ".gdb":
        candidates = sorted({n.split(".gdb/", 1)[0] + ".gdb" for n in names if ".gdb/" in n})
    else:
        candidates = [n for n in names if n.lower().endswith(inner_suffix)]

    if not candidates:
        return False, f"No {inner_suffix} found inside the downloaded archive for '{title}'."

    vsi_path = f"/vsizip/{zip_path}/{candidates[0]}"
    layer = QgsVectorLayer(vsi_path, title, "ogr")
    if not layer.isValid():
        return False, f"Could not load '{title}' from the downloaded archive."
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}'."


def _add_downloadable(rtype, result, title, portal_root):
    url = _download_source_url(result, portal_root)
    if not url:
        return False, f"Couldn't find a download URL for this {rtype} item."
    if rtype in ("GeoJSON", "KML"):
        return _add_ogr_direct(url, title)
    if rtype == "CSV":
        return _add_csv(url, title)
    if rtype == "Shapefile":
        return _add_zipped_ogr(url, title, ".shp")
    return _add_zipped_ogr(url, title, ".gdb")


def _pick_capabilities_layer(layers, parent_widget, dialog_title):
    if len(layers) == 1:
        return layers[0]
    labels = [f"{layer['name']} ({layer['title']})" for layer in layers]
    choice, ok = QInputDialog.getItem(
        parent_widget, dialog_title, "This service has multiple layers:", labels, 0, False
    )
    if not ok:
        return None
    idx = labels.index(choice)
    return layers[idx]


def _add_wms(capabilities_url, title, parent_widget=None):
    try:
        layers = portal_client.get_wms_layers(capabilities_url)
    except Exception as exc:
        return False, f"Could not read WMS capabilities: {exc}"
    if not layers:
        return False, "No WMS layers were found at that URL."

    chosen = _pick_capabilities_layer(layers, parent_widget, "Select WMS layer")
    if not chosen:
        return False, "Cancelled."

    base_url = capabilities_url.split("?")[0]
    uri = f"crs=EPSG:3857&format=image/png&layers={chosen['name']}&styles=&url={base_url}"
    layer = QgsRasterLayer(uri, title, "wms")
    if not layer.isValid():
        return False, f"Could not load WMS layer '{chosen['name']}'."
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}: {chosen['name']}'."


def _add_wfs(capabilities_url, title, parent_widget=None):
    try:
        layers = portal_client.get_wfs_layers(capabilities_url)
    except Exception as exc:
        return False, f"Could not read WFS capabilities: {exc}"
    if not layers:
        return False, "No WFS feature types were found at that URL."

    chosen = _pick_capabilities_layer(layers, parent_widget, "Select WFS feature type")
    if not chosen:
        return False, "Cancelled."

    base_url = capabilities_url.split("?")[0]
    uri = f"url='{base_url}' typename='{chosen['name']}'"
    layer = QgsVectorLayer(uri, title, "WFS")
    if not layer.isValid():
        return False, f"Could not load WFS layer '{chosen['name']}'."
    QgsProject.instance().addMapLayer(layer)
    return True, f"Added '{title}: {chosen['name']}'."
