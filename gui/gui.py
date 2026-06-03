"""KT_ROBOT Racing Car Dashboard — Main GUI (PySide6)"""
import sys, os
from datetime import datetime
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QGridLayout, QLabel, QPushButton, QComboBox, QTextEdit,
    QCheckBox, QSpinBox, QFrame, QGroupBox, QSizePolicy, QStatusBar)
from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QFont, QKeyEvent, QColor, QIcon

sys.path.insert(0, os.path.dirname(__file__))
from serial_manager import SerialManager
from protocol import (cmd_ping, cmd_motor, cmd_led_power, cmd_led_mode,
    cmd_read_ultra, cmd_read_enc, cmd_read_limit, cmd_read_all, cmd_rst_enc,
    parse_response)

# ── Color Palette ──
C_BG = "#0d1117"
C_PANEL = "#161b22"
C_BORDER = "#30363d"
C_TEXT = "#e6edf3"
C_DIM = "#8b949e"
C_RED = "#ff4757"
C_GREEN = "#00ff88"
C_CYAN = "#00d4ff"
C_YELLOW = "#ffd700"
C_ORANGE = "#ff6348"
C_ACCENT = "#e74c3c"
C_BTN = "#21262d"
C_BTN_HOVER = "#30363d"

FONT_FAMILY = "Segoe UI"
FONT_MONO = "Consolas"

GLOBAL_STYLE = f"""
QMainWindow, QWidget {{ background: {C_BG}; color: {C_TEXT}; }}
QGroupBox {{
    background: {C_PANEL}; border: 1px solid {C_BORDER}; border-radius: 8px;
    margin-top: 14px; padding: 12px 8px 8px 8px; font-weight: bold;
    font-size: 13px; color: {C_CYAN};
}}
QGroupBox::title {{ subcontrol-position: top left; padding: 2px 10px; }}
QPushButton {{
    background: {C_BTN}; color: {C_TEXT}; border: 1px solid {C_BORDER};
    border-radius: 6px; padding: 8px 16px; font-size: 13px; font-weight: 600;
}}
QPushButton:hover {{ background: {C_BTN_HOVER}; border-color: {C_CYAN}; }}
QPushButton:pressed {{ background: {C_ACCENT}; }}
QComboBox {{
    background: {C_BTN}; color: {C_TEXT}; border: 1px solid {C_BORDER};
    border-radius: 4px; padding: 4px 8px; min-width: 100px;
}}
QComboBox QAbstractItemView {{ background: {C_PANEL}; color: {C_TEXT}; }}
QSpinBox {{
    background: {C_BTN}; color: {C_TEXT}; border: 1px solid {C_BORDER};
    border-radius: 4px; padding: 4px;
}}
QCheckBox {{ color: {C_TEXT}; spacing: 6px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QTextEdit {{
    background: #0a0e14; color: {C_GREEN}; border: 1px solid {C_BORDER};
    border-radius: 6px; padding: 6px; font-family: {FONT_MONO}; font-size: 12px;
}}
QStatusBar {{ background: {C_PANEL}; color: {C_DIM}; border-top: 1px solid {C_BORDER}; }}
QLabel {{ color: {C_TEXT}; }}
"""


def make_btn(text, color=None, size=None, bold=True):
    b = QPushButton(text)
    style = ""
    if color:
        style += f"background:{color}; color:#fff; border-color:{color};"
    if size:
        style += f"font-size:{size}px;"
    if bold:
        style += "font-weight:700;"
    if style:
        b.setStyleSheet(f"QPushButton{{{style}}} QPushButton:hover{{opacity:0.8;}}")
    return b


def make_label(text, color=C_TEXT, size=13, bold=False, mono=False):
    l = QLabel(text)
    f = QFont(FONT_MONO if mono else FONT_FAMILY, size)
    f.setBold(bold)
    l.setFont(f)
    l.setStyleSheet(f"color:{color};")
    return l


def make_card(title, value_text="--", unit="", accent=C_CYAN):
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{ background:{C_PANEL}; border:1px solid {accent}44;
        border-radius:10px; padding:8px; }}
    """)
    layout = QVBoxLayout(frame)
    layout.setSpacing(2)
    t = make_label(title, color=C_DIM, size=10)
    t.setAlignment(Qt.AlignCenter)
    v = make_label(value_text, color=accent, size=22, bold=True, mono=True)
    v.setAlignment(Qt.AlignCenter)
    v.setObjectName("value")
    layout.addWidget(t)
    layout.addWidget(v)
    if unit:
        u = make_label(unit, color=C_DIM, size=9)
        u.setAlignment(Qt.AlignCenter)
        layout.addWidget(u)
    return frame, v


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🏎️ KT_ROBOT Racing Dashboard")
        self.setMinimumSize(1100, 720)
        self.serial = SerialManager()
        self.auto_timer = QTimer()
        self.auto_timer.timeout.connect(self._auto_refresh)
        self._build_ui()
        self._connect_signals()
        self._refresh_ports()
        self.setStyleSheet(GLOBAL_STYLE)
        self.statusBar().showMessage("Ready — Select COM port and connect")

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(6)
        root.setContentsMargins(10, 6, 10, 6)

        # Top racing stripe
        stripe = QFrame()
        stripe.setFixedHeight(4)
        stripe.setStyleSheet(f"background: qlineargradient(x1:0,x2:1, stop:0 {C_RED}, stop:0.5 {C_YELLOW}, stop:1 {C_GREEN});border-radius:2px;")
        root.addWidget(stripe)

        # Title bar
        title_bar = QHBoxLayout()
        title_lbl = make_label("🏁 KT_ROBOT RACING DASHBOARD", C_CYAN, 16, True)
        title_bar.addWidget(title_lbl)
        title_bar.addStretch()
        self.conn_indicator = make_label("● DISCONNECTED", C_RED, 12, True)
        title_bar.addWidget(self.conn_indicator)
        root.addLayout(title_bar)

        # Main content: left (controls) + right (sensors)
        content = QHBoxLayout()
        content.setSpacing(8)
        left = QVBoxLayout()
        left.setSpacing(6)
        right = QVBoxLayout()
        right.setSpacing(6)

        left.addWidget(self._build_connection_panel())
        left.addWidget(self._build_motor_panel())
        left.addWidget(self._build_led_panel())
        left.addWidget(self._build_extra_panel())
        left.addStretch()

        right.addWidget(self._build_sensor_panel())
        right.addWidget(self._build_log_panel())

        content.addLayout(left, 4)
        content.addLayout(right, 6)
        root.addLayout(content)

        # Bottom: emergency stop
        root.addWidget(self._build_estop())

    # ── Connection Panel ──
    def _build_connection_panel(self):
        g = QGroupBox("📡 CONNECTION")
        lay = QGridLayout(g)
        lay.setSpacing(6)
        lay.addWidget(make_label("Port:", C_DIM, 11), 0, 0)
        self.port_combo = QComboBox()
        lay.addWidget(self.port_combo, 0, 1)
        self.refresh_btn = make_btn("⟳", size=12)
        self.refresh_btn.setFixedWidth(36)
        lay.addWidget(self.refresh_btn, 0, 2)
        lay.addWidget(make_label("Baud:", C_DIM, 11), 1, 0)
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["115200", "9600", "57600", "38400"])
        lay.addWidget(self.baud_combo, 1, 1, 1, 2)
        self.connect_btn = make_btn("🔌 CONNECT", C_GREEN, 14)
        lay.addWidget(self.connect_btn, 2, 0, 1, 3)
        self.conn_status = make_label("Not connected", C_DIM, 10)
        lay.addWidget(self.conn_status, 3, 0, 1, 3)
        return g

    # ── Motor Control Panel ──
    def _build_motor_panel(self):
        g = QGroupBox("🎮 MOTOR CONTROL  [W/A/S/D/Space]")
        lay = QGridLayout(g)
        lay.setSpacing(6)
        self.btn_fwd = make_btn("▲ FWD (W)", C_CYAN, 13)
        self.btn_bwd = make_btn("▼ BWD (S)", C_ORANGE, 13)
        self.btn_left = make_btn("◄ L (A)", C_YELLOW, 13)
        self.btn_right = make_btn("► R (D)", C_YELLOW, 13)
        self.btn_stop = make_btn("■ STOP", C_RED, 14)
        self.btn_stop.setStyleSheet(f"QPushButton{{background:{C_RED};color:#fff;font-size:14px;font-weight:800;border-radius:6px;padding:10px;}}")
        lay.addWidget(self.btn_fwd, 0, 1)
        lay.addWidget(self.btn_left, 1, 0)
        lay.addWidget(self.btn_stop, 1, 1)
        lay.addWidget(self.btn_right, 1, 2)
        lay.addWidget(self.btn_bwd, 2, 1)
        self.motor_status = make_label("IDLE", C_DIM, 11, True, True)
        self.motor_status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.motor_status, 3, 0, 1, 3)
        return g

    # ── LED Panel ──
    def _build_led_panel(self):
        g = QGroupBox("💡 LED CONTROL")
        lay = QHBoxLayout(g)
        lay.setSpacing(10)
        self.btn_led_power = make_btn("⚡ POWER: OFF")
        self.btn_led_power.setCheckable(True)
        self.btn_led_mode = make_btn("💡 MODE: OFF")
        self.btn_led_mode.setCheckable(True)
        self.led_power_on = False
        self.led_mode_on = False
        lay.addWidget(self.btn_led_power)
        lay.addWidget(self.btn_led_mode)
        return g

    # ── Extra Controls ──
    def _build_extra_panel(self):
        g = QGroupBox("📊 READ CONTROLS")
        lay = QGridLayout(g)
        lay.setSpacing(4)
        self.btn_r_ultra = make_btn("📏 Ultrasonic")
        self.btn_r_enc = make_btn("🔄 Encoder")
        self.btn_r_limit = make_btn("🔘 Limit")
        self.btn_r_all = make_btn("📋 Read All")
        self.btn_rst_enc = make_btn("↺ Reset Enc")
        self.btn_ping = make_btn("📶 Ping")
        lay.addWidget(self.btn_r_ultra, 0, 0)
        lay.addWidget(self.btn_r_enc, 0, 1)
        lay.addWidget(self.btn_r_limit, 1, 0)
        lay.addWidget(self.btn_r_all, 1, 1)
        lay.addWidget(self.btn_rst_enc, 2, 0)
        lay.addWidget(self.btn_ping, 2, 1)

        auto_lay = QHBoxLayout()
        self.auto_check = QCheckBox("Auto Refresh")
        self.auto_check.setStyleSheet(f"color:{C_TEXT};")
        self.auto_spin = QSpinBox()
        self.auto_spin.setRange(100, 5000)
        self.auto_spin.setValue(500)
        self.auto_spin.setSuffix(" ms")
        auto_lay.addWidget(self.auto_check)
        auto_lay.addWidget(self.auto_spin)
        lay.addLayout(auto_lay, 3, 0, 1, 2)
        return g

    # ── Sensor Dashboard ──
    def _build_sensor_panel(self):
        g = QGroupBox("📡 SENSOR DASHBOARD")
        lay = QVBoxLayout(g)

        # Ultrasonic row
        u_row = QHBoxLayout()
        self.card_front, self.val_front = make_card("🔊 FRONT", "--", "cm", C_CYAN)
        self.card_back, self.val_back = make_card("🔊 BACK", "--", "cm", C_CYAN)
        u_row.addWidget(self.card_front)
        u_row.addWidget(self.card_back)
        lay.addLayout(u_row)

        # Encoder row
        e_row = QHBoxLayout()
        self.card_enc1, self.val_enc1 = make_card("⚙️ ENC 1", "--", "ticks", C_YELLOW)
        self.card_enc2, self.val_enc2 = make_card("⚙️ ENC 2", "--", "ticks", C_YELLOW)
        e_row.addWidget(self.card_enc1)
        e_row.addWidget(self.card_enc2)
        lay.addLayout(e_row)

        # Limit row
        l_row = QHBoxLayout()
        self.limit_indicators = []
        for i in range(1, 4):
            frame = QFrame()
            frame.setFixedSize(90, 56)
            frame.setStyleSheet(f"background:{C_PANEL};border:1px solid {C_BORDER};border-radius:8px;")
            fl = QVBoxLayout(frame)
            fl.setSpacing(1)
            fl.setContentsMargins(4, 4, 4, 4)
            t = make_label(f"LIMIT {i}", C_DIM, 9)
            t.setAlignment(Qt.AlignCenter)
            v = make_label("OPEN", C_GREEN, 12, True)
            v.setAlignment(Qt.AlignCenter)
            fl.addWidget(t)
            fl.addWidget(v)
            l_row.addWidget(frame)
            self.limit_indicators.append((frame, v))
        lay.addLayout(l_row)
        return g

    # ── Log Panel ──
    def _build_log_panel(self):
        g = QGroupBox("📝 TELEMETRY LOG")
        lay = QVBoxLayout(g)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(180)
        lay.addWidget(self.log_text)
        btn_row = QHBoxLayout()
        self.btn_clear_log = make_btn("🗑 Clear")
        btn_row.addStretch()
        btn_row.addWidget(self.btn_clear_log)
        lay.addLayout(btn_row)
        return g

    # ── Emergency Stop ──
    def _build_estop(self):
        self.btn_estop = QPushButton("🛑 EMERGENCY STOP")
        self.btn_estop.setStyleSheet(f"""
            QPushButton {{
                background: {C_RED}; color: #fff; font-size: 18px; font-weight: 900;
                border: 3px solid #ff6b6b; border-radius: 10px; padding: 14px;
                letter-spacing: 2px;
            }}
            QPushButton:hover {{ background: #cc0000; }}
            QPushButton:pressed {{ background: #990000; }}
        """)
        return self.btn_estop

    # ── Signal Connections ──
    def _connect_signals(self):
        self.refresh_btn.clicked.connect(self._refresh_ports)
        self.connect_btn.clicked.connect(self._toggle_connect)
        self.btn_fwd.clicked.connect(lambda: self._send_motor("FORWARD"))
        self.btn_bwd.clicked.connect(lambda: self._send_motor("BACKWARD"))
        self.btn_left.clicked.connect(lambda: self._send_motor("LEFT"))
        self.btn_right.clicked.connect(lambda: self._send_motor("RIGHT"))
        self.btn_stop.clicked.connect(lambda: self._send_motor("STOP"))
        self.btn_estop.clicked.connect(lambda: self._send_motor("STOP"))
        self.btn_led_power.clicked.connect(self._toggle_led_power)
        self.btn_led_mode.clicked.connect(self._toggle_led_mode)
        self.btn_r_ultra.clicked.connect(lambda: self._send_cmd(cmd_read_ultra()))
        self.btn_r_enc.clicked.connect(lambda: self._send_cmd(cmd_read_enc()))
        self.btn_r_limit.clicked.connect(lambda: self._send_cmd(cmd_read_limit()))
        self.btn_r_all.clicked.connect(lambda: self._send_cmd(cmd_read_all()))
        self.btn_rst_enc.clicked.connect(lambda: self._send_cmd(cmd_rst_enc()))
        self.btn_ping.clicked.connect(lambda: self._send_cmd(cmd_ping()))
        self.btn_clear_log.clicked.connect(self.log_text.clear)
        self.auto_check.toggled.connect(self._toggle_auto)
        self.serial.line_received.connect(self._on_line_received)
        self.serial.connection_changed.connect(self._on_connection_changed)
        self.serial.error_occurred.connect(self._on_error)

    # ── Keyboard Control ──
    def keyPressEvent(self, event: QKeyEvent):
        if not self.serial.is_connected:
            return super().keyPressEvent(event)
        if event.isAutoRepeat():
            return
        k = event.key()
        if k == Qt.Key_W: self._send_motor("FORWARD")
        elif k == Qt.Key_S: self._send_motor("BACKWARD")
        elif k == Qt.Key_A: self._send_motor("LEFT")
        elif k == Qt.Key_D: self._send_motor("RIGHT")
        elif k == Qt.Key_Space: self._send_motor("STOP")
        else: super().keyPressEvent(event)

    # ── Actions ──
    def _refresh_ports(self):
        self.port_combo.clear()
        ports = self.serial.list_ports_detailed()
        for dev, desc in ports:
            self.port_combo.addItem(f"{dev} — {desc}", dev)
        if not ports:
            self.port_combo.addItem("No ports found")

    def _toggle_connect(self):
        if self.serial.is_connected:
            self.serial.disconnect()
        else:
            port = self.port_combo.currentData()
            baud = int(self.baud_combo.currentText())
            if port and self.serial.connect(port, baud):
                QTimer.singleShot(300, lambda: self._send_cmd(cmd_ping()))

    def _send_cmd(self, cmd):
        if self.serial.send(cmd):
            self._log(f"TX → {cmd.strip()}", C_CYAN)

    def _send_motor(self, direction):
        self._send_cmd(cmd_motor(direction))
        labels = {"FORWARD":"▲ FWD","BACKWARD":"▼ BWD","LEFT":"◄ LEFT",
                  "RIGHT":"► RIGHT","STOP":"■ STOPPED"}
        colors = {"FORWARD":C_GREEN,"BACKWARD":C_ORANGE,"LEFT":C_YELLOW,
                  "RIGHT":C_YELLOW,"STOP":C_RED}
        self.motor_status.setText(labels.get(direction, direction))
        self.motor_status.setStyleSheet(f"color:{colors.get(direction, C_TEXT)};")

    def _toggle_led_power(self):
        self.led_power_on = not self.led_power_on
        state = "ON" if self.led_power_on else "OFF"
        self._send_cmd(cmd_led_power(state))
        self.btn_led_power.setText(f"⚡ POWER: {state}")
        c = C_GREEN if self.led_power_on else C_BTN
        self.btn_led_power.setStyleSheet(
            f"QPushButton{{background:{c};color:#fff;font-weight:700;border-radius:6px;padding:8px;}}")

    def _toggle_led_mode(self):
        self.led_mode_on = not self.led_mode_on
        state = "ON" if self.led_mode_on else "OFF"
        self._send_cmd(cmd_led_mode(state))
        self.btn_led_mode.setText(f"💡 MODE: {state}")
        c = C_GREEN if self.led_mode_on else C_BTN
        self.btn_led_mode.setStyleSheet(
            f"QPushButton{{background:{c};color:#fff;font-weight:700;border-radius:6px;padding:8px;}}")

    def _toggle_auto(self, checked):
        if checked and self.serial.is_connected:
            self.auto_timer.start(self.auto_spin.value())
        else:
            self.auto_timer.stop()

    def _auto_refresh(self):
        if self.serial.is_connected:
            self._send_cmd(cmd_read_all())

    # ── Response Handling ──
    @Slot(str)
    def _on_line_received(self, line):
        self._log(f"RX ← {line}", C_GREEN)
        data = parse_response(line)
        t = data.get('type')

        if t == 'PONG':
            self.statusBar().showMessage("✅ PING OK — STM32 is alive!")
        elif t == 'LIMIT_STOP':
            self.motor_status.setText("⚠ LIMIT STOP")
            self.motor_status.setStyleSheet(f"color:{C_RED};")
            self.statusBar().showMessage("⚠ Motor blocked by limit switch!")

        if t in ('ULTRA', 'ALL'):
            f, b = data.get('front', -1), data.get('back', -1)
            self.val_front.setText(str(f) if f >= 0 else "ERR")
            self.val_back.setText(str(b) if b >= 0 else "ERR")
            fc = C_RED if 0 < f < 15 else C_CYAN
            bc = C_RED if 0 < b < 15 else C_CYAN
            self.val_front.setStyleSheet(f"color:{fc};")
            self.val_back.setStyleSheet(f"color:{bc};")

        if t in ('ENC', 'ALL'):
            self.val_enc1.setText(str(data.get('enc1', '--')))
            self.val_enc2.setText(str(data.get('enc2', '--')))

        if t in ('LIMIT', 'ALL'):
            for i, key in enumerate(['l1', 'l2', 'l3']):
                v = data.get(key, 0)
                frame, lbl = self.limit_indicators[i]
                if v:
                    lbl.setText("PRESSED")
                    lbl.setStyleSheet(f"color:{C_RED};")
                    frame.setStyleSheet(f"background:{C_PANEL};border:2px solid {C_RED};border-radius:8px;")
                else:
                    lbl.setText("OPEN")
                    lbl.setStyleSheet(f"color:{C_GREEN};")
                    frame.setStyleSheet(f"background:{C_PANEL};border:1px solid {C_BORDER};border-radius:8px;")

    @Slot(bool)
    def _on_connection_changed(self, connected):
        if connected:
            self.conn_indicator.setText("● CONNECTED")
            self.conn_indicator.setStyleSheet(f"color:{C_GREEN};")
            self.connect_btn.setText("🔌 DISCONNECT")
            self.connect_btn.setStyleSheet(f"QPushButton{{background:{C_RED};color:#fff;font-weight:700;font-size:14px;border-radius:6px;padding:8px;}}")
            self.conn_status.setText(f"Connected to {self.port_combo.currentData()}")
            self.conn_status.setStyleSheet(f"color:{C_GREEN};")
            self.statusBar().showMessage("Connected — Sending PING...")
        else:
            self.conn_indicator.setText("● DISCONNECTED")
            self.conn_indicator.setStyleSheet(f"color:{C_RED};")
            self.connect_btn.setText("🔌 CONNECT")
            self.connect_btn.setStyleSheet(f"QPushButton{{background:{C_GREEN};color:#fff;font-weight:700;font-size:14px;border-radius:6px;padding:8px;}}")
            self.conn_status.setText("Not connected")
            self.conn_status.setStyleSheet(f"color:{C_DIM};")
            self.auto_timer.stop()
            self.auto_check.setChecked(False)
            self.statusBar().showMessage("Disconnected")

    @Slot(str)
    def _on_error(self, msg):
        self._log(f"⚠ ERROR: {msg}", C_RED)
        self.statusBar().showMessage(f"Error: {msg}")

    def _log(self, text, color=C_TEXT):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.log_text.append(f'<span style="color:{C_DIM}">[{ts}]</span> '
                             f'<span style="color:{color}">{text}</span>')

    def closeEvent(self, event):
        self.auto_timer.stop()
        self.serial.cleanup()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
