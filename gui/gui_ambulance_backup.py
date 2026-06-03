"""KT_ROBOT Ambulance Dashboard — Main GUI (PySide6)"""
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

# ── Color Palette (Cute Ambulance Theme) ──
C_BG = "#f0f4f8"         # Soft light blue-gray background
C_PANEL = "#ffffff"      # Pure white panels
C_BORDER = "#d1d8e0"     # Soft gray borders
C_TEXT = "#2d3436"       # Dark gray text for readability
C_DIM = "#636e72"        # Dimmed gray text
C_RED = "#ff7675"        # Soft pastel red (cross/emergency)
C_GREEN = "#55efc4"      # Mint green (ok/connected)
C_CYAN = "#74b9ff"       # Pastel blue (tech/primary)
C_YELLOW = "#ffeaa7"     # Pastel yellow
C_ORANGE = "#fab1a0"     # Pastel orange
C_ACCENT = "#ff7675"     # Accent color (red)
C_BTN = "#dfe6e9"        # Light gray for normal buttons
C_BTN_HOVER = "#b2bec3"  # Slightly darker gray for hover

FONT_FAMILY = "Segoe UI"
FONT_MONO = "Consolas"

GLOBAL_STYLE = f"""
QMainWindow, QWidget {{ background: {C_BG}; color: {C_TEXT}; }}
QGroupBox {{
    background: {C_PANEL}; border: 2px solid {C_BORDER}; border-radius: 12px;
    margin-top: 14px; padding: 12px 8px 8px 8px; font-weight: bold;
    font-size: 13px; color: #0984e3;
}}
QGroupBox::title {{ subcontrol-position: top left; padding: 2px 10px; }}
QPushButton {{
    background: {C_BTN}; color: {C_TEXT}; border: 1px solid {C_BORDER};
    border-radius: 8px; padding: 8px 16px; font-size: 13px; font-weight: 600;
}}
QPushButton:hover {{ background: {C_BTN_HOVER}; border-color: #0984e3; }}
QPushButton:pressed {{ background: {C_ACCENT}; color: white; }}
QComboBox {{
    background: {C_PANEL}; color: {C_TEXT}; border: 1px solid {C_BORDER};
    border-radius: 6px; padding: 4px 8px; min-width: 100px;
}}
QComboBox QAbstractItemView {{ background: {C_PANEL}; color: {C_TEXT}; }}
QSpinBox {{
    background: {C_PANEL}; color: {C_TEXT}; border: 1px solid {C_BORDER};
    border-radius: 6px; padding: 4px;
}}
QCheckBox {{ color: {C_TEXT}; spacing: 6px; font-weight: 500; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {C_BORDER}; border-radius: 4px; background: {C_PANEL}; }}
QCheckBox::indicator:checked {{ background: {C_CYAN}; border-color: {C_CYAN}; }}
QTextEdit {{
    background: #ffffff; color: #2d3436; border: 2px solid {C_BORDER};
    border-radius: 10px; padding: 8px; font-family: {FONT_MONO}; font-size: 12px;
}}
QStatusBar {{ background: {C_PANEL}; color: {C_DIM}; border-top: 1px solid {C_BORDER}; font-weight: 500; }}
QLabel {{ color: {C_TEXT}; }}
"""


def make_btn(text, color=None, size=None, bold=True):
    b = QPushButton(text)
    style = ""
    if color:
        # If it's a pastel color, text should be dark unless it's a strong color
        text_color = "#ffffff" if color in [C_RED, "#ff6b81"] else C_TEXT
        style += f"background:{color}; color:{text_color}; border-color:{color};"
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
        QFrame {{ background:{C_PANEL}; border:2px solid {accent};
        border-radius:12px; padding:10px; }}
    """)
    layout = QVBoxLayout(frame)
    layout.setSpacing(2)
    t = make_label(title, color=C_DIM, size=11, bold=True)
    t.setAlignment(Qt.AlignCenter)
    v = make_label(value_text, color=accent, size=24, bold=True, mono=True)
    v.setAlignment(Qt.AlignCenter)
    v.setObjectName("value")
    layout.addWidget(t)
    layout.addWidget(v)
    if unit:
        u = make_label(unit, color=C_DIM, size=10)
        u.setAlignment(Qt.AlignCenter)
        layout.addWidget(u)
    return frame, v


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🚑 KT_ROBOT Ambulance Dashboard")
        self.setMinimumSize(1100, 720)
        self.serial = SerialManager()
        self.auto_timer = QTimer()
        self.auto_timer.timeout.connect(self._auto_refresh)
        self._build_ui()
        self._connect_signals()
        self._refresh_ports()
        self.setStyleSheet(GLOBAL_STYLE)
        self.statusBar().showMessage("🏥 Ready — Select COM port and connect to the ambulance")

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(6)
        root.setContentsMargins(15, 10, 15, 10)

        # Top ambulance stripe (Red and Blue lights)
        stripe = QFrame()
        stripe.setFixedHeight(6)
        stripe.setStyleSheet(f"background: qlineargradient(x1:0,x2:1, stop:0 {C_RED}, stop:0.4 #ffffff, stop:0.6 #ffffff, stop:1 #0984e3); border-radius:3px;")
        root.addWidget(stripe)

        # Title bar
        title_bar = QHBoxLayout()
        title_lbl = make_label("🚑 KT_ROBOT AMBULANCE CONTROL", "#d63031", 18, True)
        title_bar.addWidget(title_lbl)
        title_bar.addStretch()
        self.conn_indicator = make_label("● DISCONNECTED", C_RED, 12, True)
        title_bar.addWidget(self.conn_indicator)
        root.addLayout(title_bar)

        # Main content: left (controls) + right (sensors)
        content = QHBoxLayout()
        content.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(8)
        right = QVBoxLayout()
        right.setSpacing(8)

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
        lay.setSpacing(8)
        lay.addWidget(make_label("Port:", C_DIM, 11, True), 0, 0)
        self.port_combo = QComboBox()
        lay.addWidget(self.port_combo, 0, 1)
        self.refresh_btn = make_btn("⟳", size=14)
        self.refresh_btn.setFixedWidth(40)
        lay.addWidget(self.refresh_btn, 0, 2)
        lay.addWidget(make_label("Baud:", C_DIM, 11, True), 1, 0)
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["115200", "9600", "57600", "38400"])
        lay.addWidget(self.baud_combo, 1, 1, 1, 2)
        self.connect_btn = make_btn("🔌 CONNECT", C_GREEN, 14)
        self.connect_btn.setStyleSheet(f"QPushButton{{background:{C_GREEN}; color:#2d3436; font-weight:bold; border-radius:8px; padding:10px;}}")
        lay.addWidget(self.connect_btn, 2, 0, 1, 3)
        self.conn_status = make_label("Not connected", C_DIM, 11)
        lay.addWidget(self.conn_status, 3, 0, 1, 3)
        return g

    # ── Motor Control Panel ──
    def _build_motor_panel(self):
        g = QGroupBox("🎮 AMBULANCE DRIVE [W/A/S/D/Space]")
        lay = QGridLayout(g)
        lay.setSpacing(8)
        self.btn_fwd = make_btn("▲ FWD (W)", C_CYAN, 13)
        self.btn_bwd = make_btn("▼ BWD (S)", C_ORANGE, 13)
        self.btn_left = make_btn("◄ L (A)", C_YELLOW, 13)
        self.btn_right = make_btn("► R (D)", C_YELLOW, 13)
        self.btn_stop = make_btn("■ STOP", C_RED, 14)
        self.btn_stop.setStyleSheet(f"QPushButton{{background:{C_RED};color:#fff;font-size:14px;font-weight:800;border-radius:8px;padding:10px;}}")
        lay.addWidget(self.btn_fwd, 0, 1)
        lay.addWidget(self.btn_left, 1, 0)
        lay.addWidget(self.btn_stop, 1, 1)
        lay.addWidget(self.btn_right, 1, 2)
        lay.addWidget(self.btn_bwd, 2, 1)
        self.motor_status = make_label("PARKED", C_DIM, 12, True, True)
        self.motor_status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.motor_status, 3, 0, 1, 3)
        return g

    # ── LED Panel ──
    def _build_led_panel(self):
        g = QGroupBox("🚨 SIREN & LIGHTS")
        lay = QHBoxLayout(g)
        lay.setSpacing(12)
        self.btn_led_power = make_btn("✨ HEADLIGHTS: OFF")
        self.btn_led_power.setCheckable(True)
        self.btn_led_mode = make_btn("🚨 SIREN LIGHT: OFF")
        self.btn_led_mode.setCheckable(True)
        self.led_power_on = False
        self.led_mode_on = False
        lay.addWidget(self.btn_led_power)
        lay.addWidget(self.btn_led_mode)
        return g

    # ── Extra Controls ──
    def _build_extra_panel(self):
        g = QGroupBox("🩺 DIAGNOSTICS")
        lay = QGridLayout(g)
        lay.setSpacing(6)
        self.btn_r_ultra = make_btn("📏 Ultrasonic")
        self.btn_r_enc = make_btn("🔄 Encoder")
        self.btn_r_limit = make_btn("🔘 Limit")
        self.btn_r_all = make_btn("📋 Health Check (All)")
        self.btn_rst_enc = make_btn("↺ Reset Enc")
        self.btn_ping = make_btn("📶 Ping MCU")
        lay.addWidget(self.btn_r_ultra, 0, 0)
        lay.addWidget(self.btn_r_enc, 0, 1)
        lay.addWidget(self.btn_r_limit, 1, 0)
        lay.addWidget(self.btn_r_all, 1, 1)
        lay.addWidget(self.btn_rst_enc, 2, 0)
        lay.addWidget(self.btn_ping, 2, 1)

        auto_lay = QHBoxLayout()
        self.auto_check = QCheckBox("Auto Monitor")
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
        g = QGroupBox("📊 VITALS DASHBOARD")
        lay = QVBoxLayout(g)

        # Ultrasonic row
        u_row = QHBoxLayout()
        self.card_front, self.val_front = make_card("🔊 FRONT RADAR", "--", "cm", "#0984e3")
        self.card_back, self.val_back = make_card("🔊 REAR RADAR", "--", "cm", "#0984e3")
        u_row.addWidget(self.card_front)
        u_row.addWidget(self.card_back)
        lay.addLayout(u_row)

        # Encoder row
        e_row = QHBoxLayout()
        self.card_enc1, self.val_enc1 = make_card("⚙️ WHEEL L", "--", "ticks", "#fdcb6e")
        self.card_enc2, self.val_enc2 = make_card("⚙️ WHEEL R", "--", "ticks", "#fdcb6e")
        e_row.addWidget(self.card_enc1)
        e_row.addWidget(self.card_enc2)
        lay.addLayout(e_row)

        # Limit row
        l_row = QHBoxLayout()
        self.limit_indicators = []
        for i in range(1, 4):
            frame = QFrame()
            frame.setFixedSize(110, 65)
            frame.setStyleSheet(f"background:{C_PANEL};border:2px solid {C_BORDER};border-radius:10px;")
            fl = QVBoxLayout(frame)
            fl.setSpacing(2)
            fl.setContentsMargins(6, 6, 6, 6)
            t = make_label(f"BUMPER {i}", C_DIM, 10, True)
            t.setAlignment(Qt.AlignCenter)
            v = make_label("SAFE", C_GREEN, 14, True)
            v.setAlignment(Qt.AlignCenter)
            fl.addWidget(t)
            fl.addWidget(v)
            l_row.addWidget(frame)
            self.limit_indicators.append((frame, v))
        lay.addLayout(l_row)
        return g

    # ── Log Panel ──
    def _build_log_panel(self):
        g = QGroupBox("📝 MEDICAL LOGS")
        lay = QVBoxLayout(g)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(200)
        lay.addWidget(self.log_text)
        btn_row = QHBoxLayout()
        self.btn_clear_log = make_btn("🗑 Clear Logs")
        btn_row.addStretch()
        btn_row.addWidget(self.btn_clear_log)
        lay.addLayout(btn_row)
        return g

    # ── Emergency Stop ──
    def _build_estop(self):
        self.btn_estop = QPushButton("🛑 EMERGENCY BRAKE 🛑")
        self.btn_estop.setStyleSheet(f"""
            QPushButton {{
                background: #ff6b81; color: #ffffff; font-size: 20px; font-weight: 900;
                border: 3px solid #ff4757; border-radius: 12px; padding: 16px;
                letter-spacing: 2px;
            }}
            QPushButton:hover {{ background: #ff4757; }}
            QPushButton:pressed {{ background: #c0392b; }}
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
            self._log(f"TX → {cmd.strip()}", "#0984e3") # Blue for TX

    def _send_motor(self, direction):
        self._send_cmd(cmd_motor(direction))
        labels = {"FORWARD":"▲ MOVING FWD","BACKWARD":"▼ REVERSING","LEFT":"◄ TURNING LEFT",
                  "RIGHT":"► TURNING RIGHT","STOP":"■ PARKED"}
        colors = {"FORWARD":C_CYAN,"BACKWARD":C_ORANGE,"LEFT":C_YELLOW,
                  "RIGHT":C_YELLOW,"STOP":C_RED}
        self.motor_status.setText(labels.get(direction, direction))
        self.motor_status.setStyleSheet(f"color:{colors.get(direction, C_TEXT)};")

    def _toggle_led_power(self):
        self.led_power_on = not self.led_power_on
        state = "ON" if self.led_power_on else "OFF"
        self._send_cmd(cmd_led_power(state))
        self.btn_led_power.setText(f"✨ HEADLIGHTS: {state}")
        c = C_YELLOW if self.led_power_on else C_BTN
        tc = "#2d3436" if self.led_power_on else C_TEXT
        self.btn_led_power.setStyleSheet(
            f"QPushButton{{background:{c};color:{tc};font-weight:700;border-radius:8px;padding:8px;}}")

    def _toggle_led_mode(self):
        self.led_mode_on = not self.led_mode_on
        state = "ON" if self.led_mode_on else "OFF"
        self._send_cmd(cmd_led_mode(state))
        self.btn_led_mode.setText(f"🚨 SIREN LIGHT: {state}")
        c = C_RED if self.led_mode_on else C_BTN
        tc = "#ffffff" if self.led_mode_on else C_TEXT
        self.btn_led_mode.setStyleSheet(
            f"QPushButton{{background:{c};color:{tc};font-weight:700;border-radius:8px;padding:8px;}}")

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
        self._log(f"RX ← {line}", "#00b894") # Green for RX
        data = parse_response(line)
        t = data.get('type')

        if t == 'PONG':
            self.statusBar().showMessage("✅ PING OK — Ambulance system is online!")
        elif t == 'LIMIT_STOP':
            self.motor_status.setText("⚠ COLLISION AVOIDANCE")
            self.motor_status.setStyleSheet(f"color:{C_RED};")
            self.statusBar().showMessage("⚠ Ambulance blocked by bumper switch!")

        if t in ('ULTRA', 'ALL'):
            f, b = data.get('front', -1), data.get('back', -1)
            self.val_front.setText(str(f) if f >= 0 else "ERR")
            self.val_back.setText(str(b) if b >= 0 else "ERR")
            fc = C_RED if 0 < f < 15 else "#0984e3"
            bc = C_RED if 0 < b < 15 else "#0984e3"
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
                    lbl.setText("IMPACT")
                    lbl.setStyleSheet(f"color:{C_RED};")
                    frame.setStyleSheet(f"background:#ffeaa7;border:3px solid {C_RED};border-radius:10px;")
                else:
                    lbl.setText("SAFE")
                    lbl.setStyleSheet(f"color:{C_GREEN};")
                    frame.setStyleSheet(f"background:{C_PANEL};border:2px solid {C_BORDER};border-radius:10px;")

    @Slot(bool)
    def _on_connection_changed(self, connected):
        if connected:
            self.conn_indicator.setText("● CONNECTED")
            self.conn_indicator.setStyleSheet(f"color:{C_GREEN};")
            self.connect_btn.setText("🔌 DISCONNECT")
            self.connect_btn.setStyleSheet(f"QPushButton{{background:{C_RED};color:#fff;font-weight:700;font-size:14px;border-radius:8px;padding:10px;}}")
            self.conn_status.setText(f"Connected to {self.port_combo.currentData()}")
            self.conn_status.setStyleSheet(f"color:#00b894;")
            self.statusBar().showMessage("Connected — Running diagnostics...")
        else:
            self.conn_indicator.setText("● DISCONNECTED")
            self.conn_indicator.setStyleSheet(f"color:{C_RED};")
            self.connect_btn.setText("🔌 CONNECT")
            self.connect_btn.setStyleSheet(f"QPushButton{{background:{C_GREEN};color:#2d3436;font-weight:700;font-size:14px;border-radius:8px;padding:10px;}}")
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
                             f'<span style="color:{color}"><b>{text}</b></span>')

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
