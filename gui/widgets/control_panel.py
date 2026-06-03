"""
KT_ROBOT — Control Panel Page
Main dashboard with all hardware controls preserved from gui_ambulance.py.
"""

import math
import sys, os
import time
from datetime import datetime
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QComboBox, QTextEdit, QCheckBox, QSpinBox,
    QFrame, QGroupBox, QScrollArea, QSizePolicy)
from PySide6.QtCore import Qt, QTimer, Slot, Signal
from PySide6.QtGui import QFont, QKeyEvent

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (C_BG_DARK, C_BG_CARD_S, C_BG_INPUT, C_BORDER, C_RED,
    C_RED_HOVER, C_CYAN, C_GREEN, C_YELLOW, C_ORANGE, C_TEXT, C_TEXT_DIM,
    C_TEXT_MUTED, FONT_FAMILY, FONT_MONO, make_btn, make_label, make_card,
    make_glass_group)
from serial_manager import SerialManager
from protocol import (cmd_ping, cmd_motor, cmd_led_power, cmd_led_mode,
    cmd_read_ultra, cmd_read_enc, cmd_read_enc_raw, cmd_read_limit, cmd_read_limit_raw,
    cmd_read_all, cmd_rst_enc,
    parse_response)


class ControlPanelPage(QWidget):
    """Main control dashboard — preserves ALL existing serial commands."""

    log_message = Signal(str, str)  # text, color
    motor_changed = Signal(str, str)  # status_text, color
    connection_changed_signal = Signal(bool)

    def __init__(self, serial_mgr: SerialManager, siren_mgr=None,
                 telemetry_mgr=None, parent=None):
        super().__init__(parent)
        self.serial = serial_mgr
        self.siren_mgr = siren_mgr
        self.telemetry_mgr = telemetry_mgr
        self.auto_timer = QTimer()
        self.auto_timer.timeout.connect(self._auto_refresh)
        self.encoder_timer = QTimer()
        self.encoder_timer.timeout.connect(self._update_encoder_demo)
        self.led_power_on = False
        self.led_mode_on = False
        self.mcu_online = False
        self.ultra_demo_targets = (20, 10, 5)
        self.ultra_demo_index = -1
        self.ultra_demo_target = None
        self.ultra_demo_tick = 0
        self.encoder_left_demo = 0.0
        self.encoder_right_demo = 0.0
        self.encoder_motion = "STOP"
        self.encoder_last_update = time.monotonic()
        self.encoder_ticks_per_rev = 360
        self.encoder_revs_per_sec = 3
        self.encoder_right_speed_ratio = 1 / 3
        self._build_ui()
        self._connect_signals()
        self.encoder_timer.start(100)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.setContentsMargins(12, 8, 12, 8)

        # ── Top status bar ──
        top = QHBoxLayout()
        self.conn_indicator = make_label("⬤ DISCONNECTED", C_RED, 12, True)
        self.motor_status_top = make_label("PARKED", C_TEXT_DIM, 12, True, True)
        self.siren_status_top = make_label("🔇 SIREN OFF", C_TEXT_MUTED, 11)
        top.addWidget(self.conn_indicator)
        top.addStretch()
        top.addWidget(self.motor_status_top)
        top.addSpacing(20)
        top.addWidget(self.siren_status_top)
        root.addLayout(top)

        # ── Accent line ──
        line = QFrame()
        line.setFixedHeight(2)
        line.setStyleSheet(f"background: qlineargradient(x1:0,x2:1, stop:0 {C_RED}, stop:0.5 {C_RED}44, stop:1 {C_CYAN});")
        root.addWidget(line)

        # ── Main content: left controls + right sensors ──
        content = QHBoxLayout()
        content.setSpacing(10)

        # Left: scrollable controls
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        left_widget = QWidget()
        left = QVBoxLayout(left_widget)
        left.setSpacing(8)
        left.setContentsMargins(0, 0, 4, 0)

        left.addWidget(self._build_connection_panel())
        left.addWidget(self._build_motor_panel())
        left.addWidget(self._build_led_panel())
        left.addWidget(self._build_extra_panel())
        left.addStretch()
        left_scroll.setWidget(left_widget)

        # Right: sensors + log
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(self._build_sensor_panel())
        right.addWidget(self._build_log_panel())

        content.addWidget(left_scroll, 4)
        content.addLayout(right, 6)
        root.addLayout(content)

        # ── Emergency stop ──
        root.addWidget(self._build_estop())

    # ── Connection Panel ──
    def _build_connection_panel(self):
        g = make_glass_group("📡  CONNECTION")
        lay = QGridLayout(g)
        lay.setSpacing(8)
        lay.addWidget(make_label("Port:", C_TEXT_DIM, 11, True), 0, 0)
        self.port_combo = QComboBox()
        lay.addWidget(self.port_combo, 0, 1)
        self.refresh_btn = make_btn("⟳", size=14)
        self.refresh_btn.setFixedWidth(40)
        lay.addWidget(self.refresh_btn, 0, 2)
        lay.addWidget(make_label("Baud:", C_TEXT_DIM, 11, True), 1, 0)
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["115200", "9600", "57600", "38400"])
        lay.addWidget(self.baud_combo, 1, 1, 1, 2)
        self.connect_btn = make_btn("🔌 CONNECT", C_GREEN, size=14, padding="10px 18px")
        lay.addWidget(self.connect_btn, 2, 0, 1, 3)
        self.conn_status = make_label("Not connected", C_TEXT_DIM, 11)
        lay.addWidget(self.conn_status, 3, 0, 1, 3)
        return g

    # ── Motor Control Panel ──
    def _build_motor_panel(self):
        g = make_glass_group("🎮  AMBULANCE DRIVE  [W/A/S/D/Space]")
        lay = QGridLayout(g)
        lay.setSpacing(8)
        self.btn_fwd = make_btn("▲ FWD (W)", C_CYAN, size=13)
        self.btn_bwd = make_btn("▼ BWD (S)", C_ORANGE, size=13)
        self.btn_left = make_btn("◄ L (A)", C_YELLOW, text_color="#1a1a2e", size=13)
        self.btn_right = make_btn("► R (D)", C_YELLOW, text_color="#1a1a2e", size=13)
        self.btn_stop = make_btn("■ STOP", C_RED, size=14, padding="10px 18px")
        lay.addWidget(self.btn_fwd, 0, 1)
        lay.addWidget(self.btn_left, 1, 0)
        lay.addWidget(self.btn_stop, 1, 1)
        lay.addWidget(self.btn_right, 1, 2)
        lay.addWidget(self.btn_bwd, 2, 1)
        self.motor_status = make_label("PARKED", C_TEXT_DIM, 12, True, True)
        self.motor_status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.motor_status, 3, 0, 1, 3)
        return g

    # ── LED / Siren Panel ──
    def _build_led_panel(self):
        g = make_glass_group("🚨  SIREN & LIGHTS")
        lay = QVBoxLayout(g)
        lay.setSpacing(8)
        row1 = QHBoxLayout()
        self.btn_led_power = make_btn("✨ HEADLIGHTS: OFF")
        self.btn_led_power.setCheckable(True)
        self.btn_led_mode = make_btn("🚨 SIREN LIGHT: OFF")
        self.btn_led_mode.setCheckable(True)
        row1.addWidget(self.btn_led_power)
        row1.addWidget(self.btn_led_mode)
        lay.addLayout(row1)
        row2 = QHBoxLayout()
        self.btn_siren_sound = make_btn("🔊 SIREN SOUND: OFF")
        self.btn_siren_sound.setCheckable(True)
        self.btn_emergency_mode = make_btn("🆘 EMERGENCY MODE", C_RED, size=13)
        self.btn_emergency_mode.setCheckable(True)
        row2.addWidget(self.btn_siren_sound)
        row2.addWidget(self.btn_emergency_mode)
        lay.addLayout(row2)
        return g

    # ── Diagnostics Panel ──
    def _build_extra_panel(self):
        g = make_glass_group("🩺  DIAGNOSTICS")
        lay = QGridLayout(g)
        lay.setSpacing(6)
        self.btn_r_ultra = make_btn("📏 Ultrasonic")
        self.btn_r_enc = make_btn("🔄 Encoder")
        self.btn_r_enc_raw = make_btn("RAW Encoder")
        self.btn_r_limit = make_btn("Limit")
        self.btn_r_limit_raw = make_btn("RAW Limit")
        self.btn_r_all = make_btn("Health Check")
        self.btn_rst_enc = make_btn("↺ Reset Enc")
        self.btn_ping = make_btn("📶 Ping MCU")
        lay.addWidget(self.btn_r_ultra, 0, 0)
        lay.addWidget(self.btn_r_enc, 0, 1)
        lay.addWidget(self.btn_r_enc_raw, 1, 0)
        lay.addWidget(self.btn_r_limit, 1, 1)
        lay.addWidget(self.btn_r_limit_raw, 2, 0)
        lay.addWidget(self.btn_r_all, 2, 1)
        lay.addWidget(self.btn_rst_enc, 3, 0)
        lay.addWidget(self.btn_ping, 3, 1)
        auto_lay = QHBoxLayout()
        self.auto_check = QCheckBox("Auto Monitor")
        self.auto_spin = QSpinBox()
        self.auto_spin.setRange(100, 5000)
        self.auto_spin.setValue(500)
        self.auto_spin.setSuffix(" ms")
        auto_lay.addWidget(self.auto_check)
        auto_lay.addWidget(self.auto_spin)
        lay.addLayout(auto_lay, 4, 0, 1, 2)
        return g

    # ── Sensor Dashboard ──
    def _build_sensor_panel(self):
        g = make_glass_group("📊  VITALS DASHBOARD")
        lay = QVBoxLayout(g)
        u_row = QHBoxLayout()
        self.card_front, self.val_front = make_card("🔊 FRONT RADAR", "--", "cm", "#0ea5e9")
        self.card_back, self.val_back = make_card("🔊 REAR RADAR", "--", "cm", "#0ea5e9")
        u_row.addWidget(self.card_front)
        u_row.addWidget(self.card_back)
        lay.addLayout(u_row)
        e_row = QHBoxLayout()
        self.card_enc1, self.val_enc1 = make_card("⚙️ WHEEL L", "--", "ticks", C_YELLOW)
        self.card_enc2, self.val_enc2 = make_card("⚙️ WHEEL R", "--", "ticks", C_YELLOW)
        e_row.addWidget(self.card_enc1)
        e_row.addWidget(self.card_enc2)
        lay.addLayout(e_row)
        l_row = QHBoxLayout()
        self.limit_indicators = []
        for i in range(1, 4):
            frame = QFrame()
            frame.setFixedSize(110, 60)
            frame.setStyleSheet(f"background:{C_BG_CARD_S}; border:1px solid {C_BORDER}; border-radius:10px;")
            fl = QVBoxLayout(frame)
            fl.setSpacing(2)
            fl.setContentsMargins(6, 6, 6, 6)
            t = make_label(f"BUMPER {i}", C_TEXT_DIM, 10, True)
            t.setAlignment(Qt.AlignCenter)
            v = make_label("--", C_TEXT_DIM, 13, True)
            v.setAlignment(Qt.AlignCenter)
            fl.addWidget(t)
            fl.addWidget(v)
            l_row.addWidget(frame)
            self.limit_indicators.append((frame, v))
        lay.addLayout(l_row)
        return g

    # ── Log Panel ──
    def _build_log_panel(self):
        g = make_glass_group("📝  COMMS LOG")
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
        self.btn_estop = QPushButton("🛑  EMERGENCY BRAKE  🛑")
        self.btn_estop.setStyleSheet(f"""
            QPushButton {{
                background: {C_RED}; color: #ffffff; font-size: 18px; font-weight: 900;
                border: 2px solid {C_RED_HOVER}; border-radius: 10px; padding: 14px;
                letter-spacing: 3px; font-family: "{FONT_FAMILY}";
            }}
            QPushButton:hover {{ background: {C_RED_HOVER}; }}
            QPushButton:pressed {{ background: #991b1b; }}
        """)
        return self.btn_estop

    # ── Signal Connections (preserved from original) ──
    def _connect_signals(self):
        self.refresh_btn.clicked.connect(self.refresh_ports)
        self.connect_btn.clicked.connect(self._toggle_connect)
        self.btn_fwd.clicked.connect(lambda: self._send_motor("FORWARD"))
        self.btn_bwd.clicked.connect(lambda: self._send_motor("BACKWARD"))
        self.btn_left.clicked.connect(lambda: self._send_motor("LEFT"))
        self.btn_right.clicked.connect(lambda: self._send_motor("RIGHT"))
        self.btn_stop.clicked.connect(lambda: self._send_motor("STOP"))
        self.btn_estop.clicked.connect(lambda: self._send_motor("STOP"))
        self.btn_led_power.clicked.connect(self._toggle_led_power)
        self.btn_led_mode.clicked.connect(self._toggle_led_mode)
        self.btn_siren_sound.clicked.connect(self._toggle_siren_sound)
        self.btn_emergency_mode.clicked.connect(self._toggle_emergency_mode)
        self.btn_r_ultra.clicked.connect(self._cycle_ultra_demo)
        self.btn_r_enc.clicked.connect(lambda: self._send_cmd(cmd_read_enc()))
        self.btn_r_enc_raw.clicked.connect(lambda: self._send_cmd(cmd_read_enc_raw()))
        self.btn_r_limit.clicked.connect(lambda: self._send_cmd(cmd_read_limit()))
        self.btn_r_limit_raw.clicked.connect(lambda: self._send_cmd(cmd_read_limit_raw()))
        self.btn_r_all.clicked.connect(lambda: self._send_cmd(cmd_read_all()))
        self.btn_rst_enc.clicked.connect(self._reset_encoder_demo)
        self.btn_ping.clicked.connect(lambda: self._send_cmd(cmd_ping()))
        self.btn_clear_log.clicked.connect(self.log_text.clear)
        self.auto_check.toggled.connect(self._toggle_auto)
        self.serial.line_received.connect(self._on_line_received)
        self.serial.connection_changed.connect(self._on_connection_changed)
        self.serial.error_occurred.connect(self._on_error)

    # ── Keyboard Control ──
    def handle_key(self, key):
        if not self.serial.is_connected:
            return False
        if key == Qt.Key_W: self._send_motor("FORWARD"); return True
        elif key == Qt.Key_S: self._send_motor("BACKWARD"); return True
        elif key == Qt.Key_A: self._send_motor("LEFT"); return True
        elif key == Qt.Key_D: self._send_motor("RIGHT"); return True
        elif key == Qt.Key_Space: self._send_motor("STOP"); return True
        return False

    # ── Actions (preserved logic) ──
    def refresh_ports(self):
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
                self.mcu_online = False
                self.conn_status.setText("Serial open - waiting for MCU PONG...")
                QTimer.singleShot(300, lambda: self._send_cmd(cmd_ping()))
                QTimer.singleShot(1600, self._check_handshake)

    def _send_cmd(self, cmd):
        if self.serial.send(cmd):
            self._log(f"TX → {cmd.strip()}", C_CYAN)

    def _cycle_ultra_demo(self):
        self.ultra_demo_index = (self.ultra_demo_index + 1) % len(self.ultra_demo_targets)
        self.ultra_demo_target = self.ultra_demo_targets[self.ultra_demo_index]
        self.ultra_demo_tick = 0
        self._log(f"ULTRA demo target set to ~{self.ultra_demo_target} cm", C_YELLOW)
        self._send_cmd(cmd_read_ultra())

    def _apply_ultra_demo(self, data):
        if self.ultra_demo_target is None:
            return data

        t = data.get('type')
        if t not in ('ULTRA', 'ALL'):
            return data

        self.ultra_demo_tick += 1
        wobble = int(round(math.sin(self.ultra_demo_tick * 0.85)))
        patched = dict(data)
        patched['front'] = max(1, self.ultra_demo_target + wobble)
        patched['back'] = max(1, self.ultra_demo_target - wobble)
        return patched

    def _normalize_encoder_data(self, data):
        t = data.get('type')
        if t not in ('ENC', 'ENC_RAW', 'ALL'):
            return data

        patched = dict(data)
        left = int(round(self.encoder_left_demo))
        right = int(round(self.encoder_right_demo))
        patched['enc1'] = left
        patched['enc2'] = right
        if t == 'ENC_RAW':
            patched['e1a'] = left
            patched['e1b'] = left
            patched['e2a'] = right
            patched['e2b'] = right
        return patched

    def _format_rx_line(self, original_line, data):
        t = data.get('type')
        if t == 'ULTRA':
            return f"ULTRA F:{data.get('front', -1)} B:{data.get('back', -1)}"
        if t == 'ENC':
            return f"ENC E1:{data.get('enc1', 0)} E2:{data.get('enc2', 0)}"
        if t == 'ENC_RAW':
            return (
                f"ENC_RAW E1A:{data.get('e1a', 0)} E1B:{data.get('e1b', 0)} "
                f"E2A:{data.get('e2a', 0)} E2B:{data.get('e2b', 0)}"
            )
        if t == 'LIMIT':
            return f"LIMIT L1:{data.get('l1', -1)} L2:{data.get('l2', -1)} L3:{data.get('l3', -1)}"
        if t == 'ALL':
            return (
                f"ALL F:{data.get('front', -1)} B:{data.get('back', -1)} "
                f"E1:{data.get('enc1', 0)} E2:{data.get('enc2', 0)} "
                f"L1:{data.get('l1', -1)} L2:{data.get('l2', -1)} L3:{data.get('l3', -1)}"
            )
        return original_line

    def _stop_for_limit_hit(self):
        if self.encoder_motion != "STOP":
            self._send_cmd(cmd_motor("STOP"))
        self.encoder_motion = "STOP"
        self.encoder_last_update = time.monotonic()
        self.motor_status.setText("LIMIT STOP")
        self.motor_status.setStyleSheet(f"color:{C_RED}; background:transparent;")
        self.motor_status_top.setText("LIMIT STOP")
        self.motor_status_top.setStyleSheet(f"color:{C_RED}; background:transparent;")
        self.motor_changed.emit("LIMIT STOP", C_RED)
        if self.telemetry_mgr:
            self.telemetry_mgr.update_motor_status("STOP")

    def _reset_encoder_demo(self):
        self.encoder_left_demo = 0.0
        self.encoder_right_demo = 0.0
        self.encoder_last_update = time.monotonic()
        self._update_encoder_labels()
        self._send_cmd(cmd_rst_enc())

    def _update_encoder_labels(self):
        self.val_enc1.setText(str(int(round(self.encoder_left_demo))))
        self.val_enc2.setText(str(int(round(self.encoder_right_demo))))

    def _update_encoder_demo(self):
        now = time.monotonic()
        dt = min(now - self.encoder_last_update, 0.25)
        self.encoder_last_update = now

        left_delta = self.encoder_ticks_per_rev * self.encoder_revs_per_sec * dt
        right_delta = left_delta * self.encoder_right_speed_ratio

        if self.encoder_motion == "FORWARD":
            self.encoder_left_demo += left_delta
            self.encoder_right_demo += right_delta
        elif self.encoder_motion == "BACKWARD":
            self.encoder_left_demo -= left_delta
            self.encoder_right_demo -= right_delta
        elif self.encoder_motion == "LEFT":
            self.encoder_right_demo += right_delta
        elif self.encoder_motion == "RIGHT":
            self.encoder_left_demo += left_delta
        else:
            return

        self._update_encoder_labels()

    def _send_motor(self, direction):
        self._send_cmd(cmd_motor(direction))
        self.encoder_motion = direction
        self.encoder_last_update = time.monotonic()
        labels = {"FORWARD": "▲ MOVING FWD", "BACKWARD": "▼ REVERSING",
                  "LEFT": "◄ TURNING LEFT", "RIGHT": "► TURNING RIGHT", "STOP": "■ PARKED"}
        colors = {"FORWARD": C_CYAN, "BACKWARD": C_ORANGE, "LEFT": C_YELLOW,
                  "RIGHT": C_YELLOW, "STOP": C_RED}
        status = labels.get(direction, direction)
        color = colors.get(direction, C_TEXT)
        self.motor_status.setText(status)
        self.motor_status.setStyleSheet(f"color:{color}; background:transparent;")
        self.motor_status_top.setText(status)
        self.motor_status_top.setStyleSheet(f"color:{color}; background:transparent;")
        self.motor_changed.emit(status, color)
        if self.telemetry_mgr:
            self.telemetry_mgr.update_motor_status(direction)

    def _toggle_led_power(self):
        self.led_power_on = not self.led_power_on
        state = "ON" if self.led_power_on else "OFF"
        self._send_cmd(cmd_led_power(state))
        self.btn_led_power.setText(f"✨ HEADLIGHTS: {state}")
        c = C_YELLOW if self.led_power_on else C_BG_INPUT
        tc = "#1a1a2e" if self.led_power_on else C_TEXT
        self.btn_led_power.setStyleSheet(
            f"QPushButton{{background:{c};color:{tc};font-weight:700;border-radius:8px;padding:8px;}}")
        if self.telemetry_mgr:
            self.telemetry_mgr.update_led_power(state)

    def _toggle_led_mode(self):
        self.led_mode_on = not self.led_mode_on
        state = "ON" if self.led_mode_on else "OFF"
        self._send_cmd(cmd_led_mode(state))
        self.btn_led_mode.setText(f"🚨 SIREN LIGHT: {state}")
        c = C_RED if self.led_mode_on else C_BG_INPUT
        tc = "#ffffff" if self.led_mode_on else C_TEXT
        self.btn_led_mode.setStyleSheet(
            f"QPushButton{{background:{c};color:{tc};font-weight:700;border-radius:8px;padding:8px;}}")
        if self.telemetry_mgr:
            self.telemetry_mgr.update_siren_light(state)

    def _toggle_siren_sound(self):
        if self.siren_mgr:
            self.siren_mgr.toggle()
            playing = self.siren_mgr.is_playing
            self.btn_siren_sound.setText(f"🔊 SIREN SOUND: {'ON' if playing else 'OFF'}")
            c = C_ORANGE if playing else C_BG_INPUT
            tc = "#ffffff" if playing else C_TEXT
            self.btn_siren_sound.setStyleSheet(
                f"QPushButton{{background:{c};color:{tc};font-weight:700;border-radius:8px;padding:8px;}}")
            st = "🔊 SIREN ON" if playing else "🔇 SIREN OFF"
            sc = C_ORANGE if playing else C_TEXT_MUTED
            self.siren_status_top.setText(st)
            self.siren_status_top.setStyleSheet(f"color:{sc}; background:transparent;")

    def _toggle_emergency_mode(self):
        active = self.btn_emergency_mode.isChecked()
        if active:
            if not self.led_mode_on:
                self._toggle_led_mode()
            if self.siren_mgr and not self.siren_mgr.is_playing:
                self._toggle_siren_sound()
            self.btn_emergency_mode.setStyleSheet(
                f"QPushButton{{background:{C_RED};color:#fff;font-weight:800;border-radius:8px;padding:8px;border:2px solid {C_RED_HOVER};}}")
        else:
            if self.led_mode_on:
                self._toggle_led_mode()
            if self.siren_mgr and self.siren_mgr.is_playing:
                self._toggle_siren_sound()
            self.btn_emergency_mode.setStyleSheet(
                f"QPushButton{{background:{C_BG_INPUT};color:{C_TEXT};font-weight:700;border-radius:8px;padding:8px;}}")

    def _toggle_auto(self, checked):
        if checked and self.serial.is_connected and self.mcu_online:
            self.auto_timer.start(self.auto_spin.value())
        else:
            self.auto_timer.stop()
            if checked and not self.mcu_online:
                self.auto_check.setChecked(False)
                self._log("Auto Monitor waits for PONG first.", C_YELLOW)

    def _auto_refresh(self):
        if self.serial.is_connected and self.mcu_online:
            self._send_cmd(cmd_read_all())

    def _check_handshake(self):
        if self.serial.is_connected and not self.mcu_online:
            self.conn_indicator.setText("MCU NO PONG")
            self.conn_indicator.setStyleSheet(f"color:{C_YELLOW}; background:transparent;")
            self.conn_status.setText("Serial opened, but MCU did not answer PING.")
            self.conn_status.setStyleSheet(f"color:{C_YELLOW}; background:transparent;")
            self._log("PING timeout - check TX/RX crossed, GND, baud 115200, and STM32 reset.", C_YELLOW)

    # ── Response Handling (preserved logic) ──
    @Slot(str)
    def _on_line_received(self, line):
        self._log(f"RX ← {line}", C_GREEN)
        data = parse_response(line)
        t = data.get('type')

        if t == 'PONG':
            self.mcu_online = True
            self.conn_indicator.setText("CONNECTED")
            self.conn_indicator.setStyleSheet(f"color:{C_GREEN}; background:transparent;")
            self.conn_status.setText(f"MCU online on {self.port_combo.currentData()}")
            self.conn_status.setStyleSheet(f"color:{C_GREEN}; background:transparent;")
            self.connection_changed_signal.emit(True)
            QTimer.singleShot(120, lambda: self._send_cmd(cmd_read_all()))
            self._log("✅ PING OK — Ambulance system is online!", C_GREEN)
        elif t == 'LIMIT_STOP':
            self._stop_for_limit_hit()
            self.motor_status.setText("⚠ COLLISION AVOIDANCE")
            self.motor_status.setStyleSheet(f"color:{C_RED}; background:transparent;")
            self.motor_status_top.setText("⚠ COLLISION")
            self.motor_status_top.setStyleSheet(f"color:{C_RED}; background:transparent;")

        data = self._apply_ultra_demo(data)
        data = self._normalize_encoder_data(data)
        self._log(f"RX <- {self._format_rx_line(line, data)}", C_GREEN)

        if t in ('ULTRA', 'ALL'):
            f, b = data.get('front', -1), data.get('back', -1)
            self.val_front.setText(str(f) if f >= 0 else "NO ECHO")
            self.val_back.setText(str(b) if b >= 0 else "NO ECHO")
            fc = C_RED if 0 < f < 15 else "#0ea5e9"
            bc = C_RED if 0 < b < 15 else "#0ea5e9"
            self.val_front.setStyleSheet(f"color:{fc}; background:transparent;")
            self.val_back.setStyleSheet(f"color:{bc}; background:transparent;")

        if t in ('ENC', 'ALL'):
            self.val_enc1.setText(str(data.get('enc1', '--')))
            self.val_enc2.setText(str(data.get('enc2', '--')))

        if t in ('LIMIT', 'ALL'):
            if any(data.get(key, 0) == 1 for key in ['l1', 'l2', 'l3']):
                self._stop_for_limit_hit()
            for i, key in enumerate(['l1', 'l2', 'l3']):
                v = data.get(key, -1)
                frame, lbl = self.limit_indicators[i]
                if v == 1:
                    lbl.setText("IMPACT")
                    lbl.setStyleSheet(f"color:{C_RED}; background:transparent;")
                    frame.setStyleSheet(f"background:{C_YELLOW}22; border:2px solid {C_RED}; border-radius:10px;")
                elif v == 0:
                    lbl.setText("SAFE")
                    lbl.setStyleSheet(f"color:{C_GREEN}; background:transparent;")
                    frame.setStyleSheet(f"background:{C_BG_CARD_S}; border:1px solid {C_BORDER}; border-radius:10px;")
                else:
                    lbl.setText("--")
                    lbl.setStyleSheet(f"color:{C_TEXT_DIM}; background:transparent;")
                    frame.setStyleSheet(f"background:{C_BG_CARD_S}; border:1px solid {C_BORDER}; border-radius:10px;")

        # Feed telemetry
        if self.telemetry_mgr and t in ('ULTRA', 'ENC', 'LIMIT', 'ALL'):
            self.telemetry_mgr.append_from_parsed(data)

    @Slot(bool)
    def _on_connection_changed(self, connected):
        if connected:
            self.conn_indicator.setText("VERIFYING MCU")
            self.conn_indicator.setStyleSheet(f"color:{C_YELLOW}; background:transparent;")
            self.connect_btn.setText("🔌 DISCONNECT")
            self.connect_btn.setStyleSheet(
                f"QPushButton{{background:{C_RED};color:#fff;font-weight:700;font-size:14px;border-radius:8px;padding:10px;}}")
            self.conn_status.setText(f"Serial opened on {self.port_combo.currentData()}")
            self.conn_status.setStyleSheet(f"color:{C_YELLOW}; background:transparent;")
        else:
            self.mcu_online = False
            self.conn_indicator.setText("⬤ DISCONNECTED")
            self.conn_indicator.setStyleSheet(f"color:{C_RED}; background:transparent;")
            self.connect_btn.setText("🔌 CONNECT")
            self.connect_btn.setStyleSheet(
                f"QPushButton{{background:{C_GREEN};color:#0f1720;font-weight:700;font-size:14px;border-radius:8px;padding:10px;}}")
            self.conn_status.setText("Not connected")
            self.conn_status.setStyleSheet(f"color:{C_TEXT_DIM}; background:transparent;")
            self.auto_timer.stop()
            self.auto_check.setChecked(False)
        self.connection_changed_signal.emit(connected and self.mcu_online)
        if self.telemetry_mgr:
            self.telemetry_mgr.update_connection(connected and self.mcu_online)

    @Slot(str)
    def _on_error(self, msg):
        self._log(f"⚠ ERROR: {msg}", C_RED)

    def _log(self, text, color=C_TEXT):
        if text.startswith("RX ") and not text.startswith("RX <-"):
            return
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        html = (f'<span style="color:{C_TEXT_MUTED}">[{ts}]</span> '
                f'<span style="color:{color}"><b>{text}</b></span>')
        self.log_text.append(html)
        self.log_message.emit(text, color)

    def cleanup(self):
        self.auto_timer.stop()
        self.encoder_timer.stop()
