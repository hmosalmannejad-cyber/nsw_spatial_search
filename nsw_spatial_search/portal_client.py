# Spatial Portal Search - QGIS plugin
# Copyright (C) 2026 Hamid M.
# SPDX-License-Identifier: GPL-2.0-or-later

import json
import xml.etree.ElementTree as ET

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl, QUrlQuery
from qgis.PyQt.QtNetwork import QNetworkRequest

PORTAL_PRESETS = {
    "NSW Spatial Services": "https://portal.spatial.nsw.gov.au/portal/sharing/rest",
    "ArcGIS Online": "https://www.arcgis.com/sharing/rest",
}

try:
    _NETWORK_NO_ERROR = QgsBlockingNetworkRequest.ErrorCode.NoError
except AttributeError:
    _NETWORK_NO_ERROR = QgsBlockingNetworkRequest.NoError


def _fetch(url, params=None):
    qurl = QUrl(url)
    if params:
        query = QUrlQuery()
        for key, value in params.items():
            query.addQueryItem(key, str(value))
        qurl.setQuery(query)
    request = QNetworkRequest(qurl)

    last_error = None
    for _attempt in range(2):
        blocking_request = QgsBlockingNetworkRequest()
        error = blocking_request.get(request)
        if error == _NETWORK_NO_ERROR:
            reply = blocking_request.reply()
            return bytes(reply.content())
        last_error = blocking_request.errorMessage()
    raise RuntimeError(last_error)


def search(sharing_rest_root, query, start=1, num=15):
    url = sharing_rest_root.rstrip("/") + "/search"
    params = {"q": query, "f": "json", "start": start, "num": num}
    data = _fetch(url, params)
    return json.loads(data.decode("utf-8"))


def get_service_info(service_url):
    data = _fetch(service_url.rstrip("/"), {"f": "json"})
    return json.loads(data.decode("utf-8"))


def _capabilities_layers(url, service_param, layer_tag_suffix, name_tag, title_tag):
    separator = "&" if "?" in url else "?"
    capabilities_url = f"{url}{separator}SERVICE={service_param}&REQUEST=GetCapabilities"
    xml_bytes = _fetch(capabilities_url)
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise RuntimeError(
            f"This URL didn't return valid XML (the service may have moved or the link may be stale): {exc}"
        )
    if not root.tag.endswith("Capabilities"):
        raise RuntimeError(
            f"This URL didn't return {service_param} capabilities (got <{root.tag}> instead of a Capabilities "
            "document) — the service has likely moved or the catalog link is stale."
        )
    layers = []
    for element in root.iter():
        if element.tag.endswith(layer_tag_suffix):
            name_el = None
            title_el = None
            for child in element:
                if child.tag.endswith(name_tag) and name_el is None:
                    name_el = child
                if child.tag.endswith(title_tag) and title_el is None:
                    title_el = child
            if name_el is not None and name_el.text:
                layers.append({
                    "name": name_el.text.strip(),
                    "title": (title_el.text.strip() if title_el is not None and title_el.text else name_el.text.strip()),
                })
    return layers


def get_wms_layers(url):
    return _capabilities_layers(url, "WMS", "Layer", "Name", "Title")


def get_wfs_layers(url):
    return _capabilities_layers(url, "WFS", "FeatureType", "Name", "Title")
