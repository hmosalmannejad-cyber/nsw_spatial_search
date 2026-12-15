# Spatial Portal Search - QGIS plugin
# Copyright (C) 2026 Hamid M.
# SPDX-License-Identifier: GPL-2.0-or-later

import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon

try:  # Qt6 / QGIS 4: QAction lives in QtGui
    from qgis.PyQt.QtGui import QAction
except ImportError:  # Qt5 / QGIS 3
    from qgis.PyQt.QtWidgets import QAction

from .search_dock import SearchDockWidget

_ICON_PATH = os.path.join(os.path.dirname(__file__), "resources", "icon.png")

try:
    _RIGHT_DOCK_AREA = Qt.DockWidgetArea.RightDockWidgetArea
except AttributeError:
    _RIGHT_DOCK_AREA = Qt.RightDockWidgetArea


class SpatialPortalSearchPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.dock = None
        self.action = None

    def initGui(self):
        self.dock = SearchDockWidget(self.iface, parent=self.iface.mainWindow())
        self.iface.addDockWidget(_RIGHT_DOCK_AREA, self.dock)
        self.dock.hide()

        icon = QIcon(_ICON_PATH)
        self.action = QAction(icon, "Spatial Portal Search", self.iface.mainWindow())
        self.action.setCheckable(True)
        self.action.toggled.connect(self.dock.setVisible)
        self.dock.visibilityChanged.connect(self.action.setChecked)

        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&Spatial Portal Search", self.action)

    def unload(self):
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginMenu("&Spatial Portal Search", self.action)
        self.iface.removeDockWidget(self.dock)
        self.dock.deleteLater()
        self.dock = None
        self.action = None
