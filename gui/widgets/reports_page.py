"""
KT_ROBOT — Reports Page
Real-time telemetry table, charts (pyqtgraph), and CSV export.
"""

import sys, os
from datetime import datetime
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QFileDialog, QSplitter, QFrame)
from PySide6.QtCore import Qt, Slot

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (C_BG_DARK, C_BG_CARD_S, C_BG_INPUT, C_BORDER, C_RED,
    C_CYAN, C_GREEN, C_YELLOW, C_TEXT, C_TEXT_DIM, C_TEXT_MUTED,
    FONT_FAMILY, make_btn, make_label, make_glass_group)

# Try importing pyqtgraph
PYQTGRAPH_AVAILABLE = False
try:
    import pyqtgraph as pg
    PYQTGRAPH_AVAILABLE = True
except ImportError:
    pass

COLUMNS = ["Time", "Front", "Rear", "Enc L", "Enc R",
           "L1", "L2", "L3", "Motor", "LED", "Siren", "Conn"]


class ReportsPage(QWidget):
    """Telemetry report with live table, charts, and CSV export."""

    def __init__(self, telemetry_mgr, parent=None):
        super().__init__(parent)
        self.telemetry = telemetry_mgr
        self._chart_data = {"front": [], "rear": [], "enc_l": [], "enc_r": [], "time": []}
        self._max_chart_points = 200
        self._build_ui()
        if self.telemetry:
            self.telemetry.record_added.connect(self._on_record)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.setContentsMargins(12, 8, 12, 8)

        # ── Title + toolbar ──
        top = QHBoxLayout()
        top.addWidget(make_label("📊  TELEMETRY REPORT", C_CYAN, 16, True))
        top.addStretch()
        self.rec_count_label = make_label("Records: 0", C_TEXT_DIM, 11)
        top.addWidget(self.rec_count_label)
        root.addLayout(top)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.btn_start = make_btn("⏺ Start Recording", C_GREEN, text_color="#0f1720")
        self.btn_stop = make_btn("⏹ Stop Recording", C_RED)
        self.btn_stop.setEnabled(False)
        self.btn_export = make_btn("💾 Export CSV")
        self.btn_clear = make_btn("🗑 Clear")
        self.btn_snapshot = make_btn("📸 Snapshot")
        toolbar.addWidget(self.btn_start)
        toolbar.addWidget(self.btn_stop)
        toolbar.addWidget(self.btn_export)
        toolbar.addWidget(self.btn_clear)
        toolbar.addWidget(self.btn_snapshot)
        toolbar.addStretch()
        root.addLayout(toolbar)

        # ── Splitter: table + charts ──
        splitter = QSplitter(Qt.Vertical)
        splitter.setStyleSheet(f"QSplitter::handle{{background:{C_BORDER}; height:3px;}}")

        # Table
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(f"""
            QTableWidget {{ alternate-background-color: {C_BG_INPUT}; }}
        """)
        splitter.addWidget(self.table)

        # Charts area
        if PYQTGRAPH_AVAILABLE:
            chart_widget = self._build_charts()
            splitter.addWidget(chart_widget)
        else:
            fallback = QLabel("📈 Install pyqtgraph for real-time charts\n  pip install pyqtgraph")
            fallback.setAlignment(Qt.AlignCenter)
            fallback.setStyleSheet(f"color:{C_TEXT_MUTED}; font-size:14px; padding:30px; background:{C_BG_CARD_S}; border:1px solid {C_BORDER}; border-radius:10px;")
            splitter.addWidget(fallback)

        splitter.setSizes([400, 300])
        root.addWidget(splitter)

        # Connections
        self.btn_start.clicked.connect(self._start_recording)
        self.btn_stop.clicked.connect(self._stop_recording)
        self.btn_export.clicked.connect(self._export_csv)
        self.btn_clear.clicked.connect(self._clear)
        self.btn_snapshot.clicked.connect(self._snapshot)

    def _build_charts(self):
        """Build pyqtgraph chart widgets."""
        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setSpacing(6)
        lay.setContentsMargins(0, 4, 0, 0)

        pg.setConfigOptions(antialias=True)
        bg_color = (15, 23, 32)

        # Distance chart
        self.dist_plot = pg.PlotWidget(title="Distance (cm)")
        self.dist_plot.setBackground(bg_color)
        self.dist_plot.showGrid(x=True, y=True, alpha=0.2)
        self.dist_plot.setLabel('left', 'cm')
        self.dist_plot.addLegend(offset=(10, 10))
        self.curve_front = self.dist_plot.plot([], pen=pg.mkPen('#0ea5e9', width=2), name='Front')
        self.curve_rear = self.dist_plot.plot([], pen=pg.mkPen('#f97316', width=2), name='Rear')
        lay.addWidget(self.dist_plot)

        # Encoder chart
        self.enc_plot = pg.PlotWidget(title="Encoders (ticks)")
        self.enc_plot.setBackground(bg_color)
        self.enc_plot.showGrid(x=True, y=True, alpha=0.2)
        self.enc_plot.setLabel('left', 'ticks')
        self.enc_plot.addLegend(offset=(10, 10))
        self.curve_enc_l = self.enc_plot.plot([], pen=pg.mkPen('#f59e0b', width=2), name='Left')
        self.curve_enc_r = self.enc_plot.plot([], pen=pg.mkPen('#a855f7', width=2), name='Right')
        lay.addWidget(self.enc_plot)

        return container

    # ── Recording Controls ──
    def _start_recording(self):
        if self.telemetry:
            self.telemetry.is_recording = True
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_start.setText("⏺ Recording...")

    def _stop_recording(self):
        if self.telemetry:
            self.telemetry.is_recording = False
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.btn_start.setText("⏺ Start Recording")

    def _export_csv(self):
        if not self.telemetry or self.telemetry.record_count == 0:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Telemetry CSV", f"telemetry_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV Files (*.csv)")
        if path and self.telemetry.export_csv(path):
            pass  # success

    def _clear(self):
        if self.telemetry:
            self.telemetry.clear()
        self.table.setRowCount(0)
        self._chart_data = {"front": [], "rear": [], "enc_l": [], "enc_r": [], "time": []}
        if PYQTGRAPH_AVAILABLE:
            self.curve_front.setData([])
            self.curve_rear.setData([])
            self.curve_enc_l.setData([])
            self.curve_enc_r.setData([])
        self.rec_count_label.setText("Records: 0")

    def _snapshot(self):
        """Save current state as CSV snapshot."""
        if not self.telemetry:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Snapshot", f"snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV Files (*.csv)")
        if path:
            self.telemetry.export_csv(path)

    # ── Data Ingestion ──
    @Slot(dict)
    def _on_record(self, rec):
        """Handle new telemetry record."""
        row = self.table.rowCount()
        self.table.insertRow(row)

        values = [
            rec.get('timestamp', ''),
            str(rec.get('front_dist', '--')),
            str(rec.get('rear_dist', '--')),
            str(rec.get('enc_left', '--')),
            str(rec.get('enc_right', '--')),
            str(rec.get('limit_1', 0)),
            str(rec.get('limit_2', 0)),
            str(rec.get('limit_3', 0)),
            rec.get('motor_status', '--'),
            rec.get('led_power', '--'),
            rec.get('siren_light', '--'),
            rec.get('connection', '--'),
        ]

        for col, val in enumerate(values):
            item = QTableWidgetItem(val)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, col, item)

        self.table.scrollToBottom()

        # Trim table rows
        max_rows = 500
        while self.table.rowCount() > max_rows:
            self.table.removeRow(0)

        count = self.telemetry.record_count if self.telemetry else row + 1
        self.rec_count_label.setText(f"Records: {count}")

        # Update charts
        if PYQTGRAPH_AVAILABLE:
            self._update_charts(rec)

    def _update_charts(self, rec):
        cd = self._chart_data
        cd["time"].append(len(cd["time"]))
        cd["front"].append(rec.get('front_dist', 0))
        cd["rear"].append(rec.get('rear_dist', 0))
        cd["enc_l"].append(rec.get('enc_left', 0))
        cd["enc_r"].append(rec.get('enc_right', 0))

        # Trim
        if len(cd["time"]) > self._max_chart_points:
            for k in cd:
                cd[k] = cd[k][-self._max_chart_points:]

        t = cd["time"]
        self.curve_front.setData(t, cd["front"])
        self.curve_rear.setData(t, cd["rear"])
        self.curve_enc_l.setData(t, cd["enc_l"])
        self.curve_enc_r.setData(t, cd["enc_r"])
