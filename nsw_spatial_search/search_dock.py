# Spatial Portal Search - QGIS plugin
# Copyright (C) 2026 Hamid M.
# SPDX-License-Identifier: GPL-2.0-or-later

from qgis.core import Qgis
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDockWidget,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import layer_loader, portal_client

try:
    _LEVEL_SUCCESS = Qgis.MessageLevel.Success
    _LEVEL_WARNING = Qgis.MessageLevel.Warning
except AttributeError:
    _LEVEL_SUCCESS = Qgis.Success
    _LEVEL_WARNING = Qgis.Warning


class SearchDockWidget(QDockWidget):
    def __init__(self, iface, parent=None):
        super().__init__("Spatial Portal Search", parent)
        self.iface = iface
        self.setObjectName("SpatialPortalSearchDock")

        self._results = []
        self._start = 1
        self._history = [1]
        self._next_start = -1
        self._search_root = None

        self._build_ui()

    def _build_ui(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        tabs = QTabWidget()
        tabs.addTab(self._build_search_tab(), "Search Portal")
        tabs.addTab(self._build_url_tab(), "Add by URL")
        layout.addWidget(tabs)
        self.setWidget(container)

    def _build_search_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        portal_row = QHBoxLayout()
        self.portal_combo = QComboBox()
        self.portal_combo.setEditable(True)
        for name, root in portal_client.PORTAL_PRESETS.items():
            self.portal_combo.addItem(name, root)
        portal_row.addWidget(QLabel("Portal:"))
        portal_row.addWidget(self.portal_combo)
        layout.addLayout(portal_row)

        format_row = QHBoxLayout()
        self.format_combo = QComboBox()
        self.format_combo.addItem("Any format", None)
        self.format_combo.addItem("Feature Service (vector)", "Feature Service")
        self.format_combo.addItem("Map Service (raster)", "Map Service")
        self.format_combo.addItem("Image Service (raster)", "Image Service")
        self.format_combo.addItem("Vector Tile Service", "Vector Tile Service")
        self.format_combo.addItem("WMS", "WMS")
        self.format_combo.addItem("WFS", "WFS")
        self.format_combo.addItem("Web Map", "Web Map")
        self.format_combo.addItem("Web Mapping Application", "Web Mapping Application")
        self.format_combo.addItem("CSV", "CSV")
        self.format_combo.addItem("GeoJSON", "GeoJSON")
        self.format_combo.addItem("KML", "KML")
        self.format_combo.addItem("Shapefile", "Shapefile")
        self.format_combo.addItem("File Geodatabase", "File Geodatabase")
        format_row.addWidget(QLabel("Format:"))
        format_row.addWidget(self.format_combo)
        layout.addLayout(format_row)

        search_row = QHBoxLayout()
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("e.g. cadastre, flood, zoning")
        self.query_edit.returnPressed.connect(self._on_search_clicked)
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self._on_search_clicked)
        search_row.addWidget(self.query_edit)
        search_row.addWidget(self.search_button)
        layout.addLayout(search_row)

        self.results_list = QListWidget()
        self.results_list.itemDoubleClicked.connect(lambda _item: self._on_add_clicked())
        layout.addWidget(self.results_list)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        nav_row = QHBoxLayout()
        self.prev_button = QPushButton("Prev")
        self.prev_button.setEnabled(False)
        self.prev_button.clicked.connect(self._on_prev_clicked)
        self.next_button = QPushButton("Next")
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(self._on_next_clicked)
        self.add_button = QPushButton("Add to Map")
        self.add_button.clicked.connect(self._on_add_clicked)
        nav_row.addWidget(self.prev_button)
        nav_row.addWidget(self.next_button)
        nav_row.addStretch()
        nav_row.addWidget(self.add_button)
        layout.addLayout(nav_row)

        return widget

    def _build_url_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        type_row = QHBoxLayout()
        self.url_type_combo = QComboBox()
        self.url_type_combo.addItem("ArcGIS Feature Service (vector)", "Feature Service")
        self.url_type_combo.addItem("ArcGIS Map/Image Service (raster)", "Map Service")
        self.url_type_combo.addItem("WMS", "WMS")
        self.url_type_combo.addItem("WFS", "WFS")
        self.url_type_combo.addItem("GeoJSON", "GeoJSON")
        self.url_type_combo.addItem("KML", "KML")
        type_row.addWidget(QLabel("Type:"))
        type_row.addWidget(self.url_type_combo)
        layout.addLayout(type_row)

        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://.../FeatureServer  or  .../MapServer/WMSServer  ...")
        layout.addWidget(self.url_edit)

        name_row = QHBoxLayout()
        self.url_name_edit = QLineEdit()
        self.url_name_edit.setPlaceholderText("Layer name (optional)")
        name_row.addWidget(QLabel("Name:"))
        name_row.addWidget(self.url_name_edit)
        layout.addLayout(name_row)

        self.url_add_button = QPushButton("Add to Map")
        self.url_add_button.clicked.connect(self._on_url_add_clicked)
        layout.addWidget(self.url_add_button)

        layout.addStretch()
        return widget

    def _current_root(self):
        text = self.portal_combo.currentText().strip()
        return portal_client.PORTAL_PRESETS.get(text, text)

    def _on_search_clicked(self):
        query = self.query_edit.text().strip()
        format_filter = self.format_combo.currentData()
        if not query and not format_filter:
            return
        self._start = 1
        self._history = [1]
        self._run_search()

    def _build_query(self):
        query = self.query_edit.text().strip()
        format_filter = self.format_combo.currentData()
        if format_filter:
            query = f'{query} type:"{format_filter}"' if query else f'type:"{format_filter}"'
        return query

    def _run_search(self):
        root = self._current_root()
        query = self._build_query()
        if not root or not query:
            return

        self.search_button.setEnabled(False)
        self._search_root = root
        try:
            data = portal_client.search(root, query, start=self._start, num=15)
        except Exception as exc:
            self.status_label.setText(f"Search failed: {exc}")
            self._results = []
            self.results_list.clear()
            return
        finally:
            self.search_button.setEnabled(True)

        self._results = data.get("results", [])
        self._next_start = data.get("nextStart", -1)
        total = data.get("total", len(self._results))

        self.results_list.clear()
        for result in self._results:
            label = f"{result.get('title', '(untitled)')} — {result.get('type', '?')} ({result.get('owner', '')})"
            self.results_list.addItem(label)

        shown_from = self._start if self._results else 0
        shown_to = self._start + len(self._results) - 1 if self._results else 0
        self.status_label.setText(f"{shown_from}-{shown_to} of {total}")
        self.next_button.setEnabled(self._next_start not in (-1, None))
        self.prev_button.setEnabled(len(self._history) > 1)

    def _on_next_clicked(self):
        if self._next_start and self._next_start != -1:
            self._history.append(self._next_start)
            self._start = self._next_start
            self._run_search()

    def _on_prev_clicked(self):
        if len(self._history) > 1:
            self._history.pop()
            self._start = self._history[-1]
            self._run_search()

    def _on_add_clicked(self):
        row = self.results_list.currentRow()
        if row < 0 or row >= len(self._results):
            return
        result = self._results[row]
        ok, message = layer_loader.add_result_as_layer(result, parent_widget=self, portal_root=self._search_root)
        self._show_message(message, ok)

    def _on_url_add_clicked(self):
        url = self.url_edit.text().strip()
        if not url:
            return
        rtype = self.url_type_combo.currentData()
        default_name = url.rstrip("/").rsplit("/", 1)[-1] or "Layer"
        name = self.url_name_edit.text().strip() or default_name
        result = {"type": rtype, "url": url, "title": name}
        ok, message = layer_loader.add_result_as_layer(result, parent_widget=self)
        self._show_message(message, ok)

    def _show_message(self, message, ok):
        if self.iface is not None:
            level = _LEVEL_SUCCESS if ok else _LEVEL_WARNING
            self.iface.messageBar().pushMessage("Spatial Portal Search", message, level=level, duration=6)
        else:
            self.status_label.setText(message)
