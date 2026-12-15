# Spatial Portal Search - QGIS plugin
# Copyright (C) 2026 Hamid M.
# SPDX-License-Identifier: GPL-2.0-or-later

import json

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl, QUrlQuery, QXmlStreamReader
from qgis.PyQt.QtNetwork import QNetworkRequest

PORTAL_PRESETS = {
    "NSW Spatial Services": "https://portal.spatial.nsw.gov.au/portal/sharing/rest",
    "ArcGIS Online": "https://www.arcgis.com/sharing/rest",
}

_NETWORK_NO_ERROR = QgsBlockingNetworkRequest.ErrorCode.NoError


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

    # Qt's streaming XML reader is used instead of xml.etree: it does not
    # resolve external entities or expand entity definitions, so a malicious
    # capabilities document can't trigger XXE or "billion laughs" attacks.
    reader = QXmlStreamReader(xml_bytes)
    root_name = None
    stack = []  # open element names
    found = []  # every layer element in document order: [depth, name, title]
    open_layers = []  # the layer elements currently open
    while not reader.atEnd():
        reader.readNext()
        if reader.isStartElement():
            local = str(reader.name())
            if root_name is None:
                root_name = local
                if not root_name.endswith("Capabilities"):
                    raise RuntimeError(
                        f"This URL didn't return {service_param} capabilities (got <{root_name}> instead of a "
                        "Capabilities document) - the service has likely moved or the catalog link is stale."
                    )
            parent_is_layer = bool(open_layers) and open_layers[-1][0] == len(stack)
            if parent_is_layer and local in (name_tag, title_tag):
                text = reader.readElementText().strip()  # also consumes the end tag
                entry = open_layers[-1]
                if local == name_tag and entry[1] is None:
                    entry[1] = text
                elif local == title_tag and entry[2] is None:
                    entry[2] = text
                continue
            stack.append(local)
            if local.endswith(layer_tag_suffix):
                entry = [len(stack), None, None]
                open_layers.append(entry)
                found.append(entry)
        elif reader.isEndElement():
            if open_layers and open_layers[-1][0] == len(stack):
                open_layers.pop()
            if stack:
                stack.pop()
    if reader.hasError():
        raise RuntimeError(
            "This URL didn't return valid XML (the service may have moved or the link may be stale): "
            f"{reader.errorString()}"
        )
    if root_name is None:
        raise RuntimeError("This URL returned an empty response instead of a capabilities document.")
    return [{"name": name, "title": title or name} for _depth, name, title in found if name]


def get_wms_layers(url):
    return _capabilities_layers(url, "WMS", "Layer", "Name", "Title")


def get_wfs_layers(url):
    return _capabilities_layers(url, "WFS", "FeatureType", "Name", "Title")
