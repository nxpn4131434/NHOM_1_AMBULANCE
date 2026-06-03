"""
KT_ROBOT — Log Page
Full-screen log viewer with search and auto-scroll.
"""

import sys, os
from datetime import datetime
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QCheckBox)
from PySide6.QtCore import Qt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (C_BG_INPUT, C_BORDER, C_CYAN, C_TEXT, C_TEXT_DIM,
    C_TEXT_MUTED, make_btn, make_label)


class LogPage(QWidget):
    """Full-screen log viewer with search and filtering."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._auto_scroll = True
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.setContentsMargins(12, 8, 12, 8)

        # ── Title ──
        top = QHBoxLayout()
        top.addWidget(make_label("📝  COMMUNICATION LOGS", C_CYAN, 16, True))
        top.addStretch()
        root.addLayout(top)

        # ── Search bar ──
        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Filter logs...")
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background: {C_BG_INPUT}; color: {C_TEXT};
                border: 1px solid {C_BORDER}; border-radius: 6px;
                padding: 6px 12px; font-size: 13px;
            }}
            QLineEdit:focus {{ border-color: {C_CYAN}; }}
        """)
        self.search_input.textChanged.connect(self._filter_logs)
        search_row.addWidget(self.search_input, 1)

        self.auto_scroll_check = QCheckBox("Auto-scroll")
        self.auto_scroll_check.setChecked(True)
        self.auto_scroll_check.toggled.connect(self._toggle_auto_scroll)
        search_row.addWidget(self.auto_scroll_check)

        btn_clear = make_btn("🗑 Clear All")
        btn_clear.clicked.connect(self._clear)
        search_row.addWidget(btn_clear)

        root.addLayout(search_row)

        # ── Log text ──
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet(f"""
            QTextEdit {{
                background: #080e16; color: {C_TEXT};
                border: 1px solid {C_BORDER}; border-radius: 10px;
                padding: 10px; font-family: Consolas; font-size: 12px;
            }}
        """)
        root.addWidget(self.log_text)

        # ── Stats ──
        self.stats_label = make_label("Lines: 0", C_TEXT_MUTED, 11)
        root.addWidget(self.stats_label)

        self._all_entries = []

    def append_log(self, text, color=C_TEXT):
        """Add a log entry."""
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        html = (f'<span style="color:{C_TEXT_MUTED}">[{ts}]</span> '
                f'<span style="color:{color}"><b>{text}</b></span>')
        self._all_entries.append((ts, text, color, html))

        # Trim
        if len(self._all_entries) > 5000:
            self._all_entries = self._all_entries[-4000:]

        # Apply filter
        filt = self.search_input.text().lower()
        if not filt or filt in text.lower():
            self.log_text.append(html)

        if self._auto_scroll:
            sb = self.log_text.verticalScrollBar()
            sb.setValue(sb.maximum())

        self.stats_label.setText(f"Lines: {len(self._all_entries)}")

    def _filter_logs(self, text):
        """Re-display logs matching filter."""
        filt = text.lower()
        self.log_text.clear()
        for ts, msg, color, html in self._all_entries:
            if not filt or filt in msg.lower():
                self.log_text.append(html)

    def _toggle_auto_scroll(self, checked):
        self._auto_scroll = checked

    def _clear(self):
        self._all_entries.clear()
        self.log_text.clear()
        self.stats_label.setText("Lines: 0")
