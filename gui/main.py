"""
KT_ROBOT Ambulance Dashboard v2.0 — Main Entry Point
Futuristic multi-page ambulance control system.

Usage:
    python main.py
"""

import sys
import os

# Ensure gui/ is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QStackedWidget
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeyEvent, QFont

from serial_manager import SerialManager
from managers.telemetry_manager import TelemetryManager
from managers.siren_sound_manager import SirenSoundManager
from theme import build_global_style, C_BG_DARK, C_RED, C_CYAN, C_GREEN, C_YELLOW, C_TEXT_DIM, FONT_FAMILY

from widgets.sidebar import Sidebar
from widgets.home_page import HomePage
from widgets.control_panel import ControlPanelPage
from widgets.reports_page import ReportsPage
from widgets.settings_page import VehicleSettingsPage
from widgets.log_page import LogPage


class MainWindow(QMainWindow):
    """Main application window with sidebar navigation and page stack."""

    PAGE_KEYS = ["home", "control", "reports", "settings", "logs"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("🚑 KT_ROBOT Ambulance Dashboard v2.0")
        self.setMinimumSize(1200, 750)

        # ── Core managers ──
        self.serial = SerialManager()
        self.telemetry = TelemetryManager()
        self.siren = SirenSoundManager()

        # Forward siren warnings to log
        self.siren.warning.connect(self._on_siren_warning)

        # ── Build UI ──
        self._build_ui()
        self._wire_signals()

        # ── Apply theme ──
        self.setStyleSheet(build_global_style(C_RED))

        # ── Initial state ──
        self.statusBar().showMessage("🏥 Ready — Select COM port and connect to the ambulance")
        self.statusBar().setStyleSheet(f"background:#0a1018; color:{C_TEXT_DIM}; border-top:1px solid #1e3048; padding:4px 12px;")

        # Refresh ports on start
        QTimer.singleShot(100, self.control_page.refresh_ports)

    def _build_ui(self):
        central = QWidget()
        central.setStyleSheet(f"background:{C_BG_DARK};")
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── Sidebar ──
        self.sidebar = Sidebar()
        root_layout.addWidget(self.sidebar)

        # ── Page stack ──
        self.stack = QStackedWidget()
        self.stack.setStyleSheet(f"background:{C_BG_DARK};")

        # Create pages
        self.home_page = HomePage()
        self.control_page = ControlPanelPage(self.serial, self.siren, self.telemetry)
        self.reports_page = ReportsPage(self.telemetry)
        self.settings_page = VehicleSettingsPage()
        self.log_page = LogPage()

        # Add to stack (order matches PAGE_KEYS)
        self.stack.addWidget(self.home_page)      # 0: home
        self.stack.addWidget(self.control_page)    # 1: control
        self.stack.addWidget(self.reports_page)    # 2: reports
        self.stack.addWidget(self.settings_page)   # 3: settings
        self.stack.addWidget(self.log_page)        # 4: logs

        root_layout.addWidget(self.stack, 1)

        # Start at home
        self.stack.setCurrentIndex(0)

    def _wire_signals(self):
        # Sidebar navigation
        self.sidebar.page_changed.connect(self._on_page_changed)

        # Home page → control panel
        self.home_page.open_control_panel.connect(self._go_to_control)

        # Control panel → sidebar indicators
        self.control_page.connection_changed_signal.connect(self.sidebar.set_connected)
        self.control_page.motor_changed.connect(self._on_motor_changed)

        # Control panel log → log page
        self.control_page.log_message.connect(self.log_page.append_log)

        # Settings → color propagation
        self.settings_page.theme_changed.connect(self._on_theme_changed)

        # Connection changes also update control page connection via serial signals
        # (already wired inside ControlPanelPage.__init__)

    def _on_page_changed(self, key):
        """Handle sidebar navigation."""
        if key in self.PAGE_KEYS:
            idx = self.PAGE_KEYS.index(key)
            self.stack.setCurrentIndex(idx)

            # Reset home animation when navigating back
            if key == "home":
                self.home_page.reset_animation()

    def _go_to_control(self):
        """Transition from home to control panel."""
        self.stack.setCurrentIndex(1)
        self.sidebar.set_active_page("control")

    def _on_motor_changed(self, status_text, color):
        """Update sidebar motor indicator."""
        char_map = {
            "▲ MOVING FWD": "▲",
            "▼ REVERSING": "▼",
            "◄ TURNING LEFT": "◄",
            "► TURNING RIGHT": "►",
            "■ PARKED": "P",
            "⚠ COLLISION AVOIDANCE": "!",
        }
        char = char_map.get(status_text, "?")
        self.sidebar.set_motor_status(char, color)

    def _on_theme_changed(self, color):
        """Propagate vehicle color to all pages."""
        self.home_page.set_vehicle_color(color)

    def _on_siren_warning(self, msg):
        """Log siren warnings."""
        self.log_page.append_log(f"⚠ SIREN: {msg}", C_YELLOW)

    # ── Keyboard forwarding ──
    def keyPressEvent(self, event: QKeyEvent):
        if event.isAutoRepeat():
            return
        # Forward WASD/Space to control page if it's active
        if self.stack.currentIndex() == 1:  # Control page
            if self.control_page.handle_key(event.key()):
                return
        super().keyPressEvent(event)

    # ── Cleanup ──
    def closeEvent(self, event):
        self.control_page.cleanup()
        self.siren.cleanup()
        self.serial.cleanup()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont(FONT_FAMILY, 11))

    # Create assets directory if needed
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    os.makedirs(assets_dir, exist_ok=True)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
