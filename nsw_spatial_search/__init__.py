# Spatial Portal Search - QGIS plugin
# Copyright (C) 2026 Hamid M.
# SPDX-License-Identifier: GPL-2.0-or-later

def classFactory(iface):
    from .plugin import SpatialPortalSearchPlugin
    return SpatialPortalSearchPlugin(iface)
