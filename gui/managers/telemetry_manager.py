"""
KT_ROBOT — Telemetry Manager
Collects timestamped sensor data for reports and CSV export.
"""

import csv
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from PySide6.QtCore import QObject, Signal


@dataclass
class TelemetryRecord:
    """Single telemetry snapshot."""
    timestamp: str = ""
    front_dist: int = -1
    rear_dist: int = -1
    enc_left: int = 0
    enc_right: int = 0
    limit_1: int = -1
    limit_2: int = -1
    limit_3: int = -1
    motor_status: str = "PARKED"
    led_power: str = "OFF"
    siren_light: str = "OFF"
    connection: str = "DISCONNECTED"


# CSV column headers
CSV_HEADERS = [
    "Timestamp", "Front Dist (cm)", "Rear Dist (cm)",
    "Encoder L", "Encoder R",
    "Limit 1", "Limit 2", "Limit 3",
    "Motor Status", "LED Power", "Siren Light", "Connection"
]


class TelemetryManager(QObject):
    """
    Manages telemetry record collection with a rolling buffer.

    Signals:
        record_added(dict): Emitted when a new record is appended.
    """
    record_added = Signal(dict)

    MAX_RECORDS = 1000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._records: List[TelemetryRecord] = []
        self._recording = False

        # Current state snapshot (updated continuously regardless of recording)
        self._current = TelemetryRecord()

    # ── Properties ──────────────────────────────────────────────────────

    @property
    def is_recording(self) -> bool:
        return self._recording

    @is_recording.setter
    def is_recording(self, value: bool):
        self._recording = value

    @property
    def record_count(self) -> int:
        return len(self._records)

    # ── State Updates ───────────────────────────────────────────────────

    def update_motor_status(self, status: str):
        self._current.motor_status = status

    def update_led_power(self, state: str):
        self._current.led_power = state

    def update_siren_light(self, state: str):
        self._current.siren_light = state

    def update_connection(self, connected: bool):
        self._current.connection = "CONNECTED" if connected else "DISCONNECTED"

    # ── Data Ingestion ──────────────────────────────────────────────────

    def append_from_parsed(self, data: dict):
        """
        Called when parse_response() returns ULTRA, ENC, LIMIT, or ALL data.
        Creates a timestamped record and appends it if recording.
        """
        t = data.get('type', '')

        # Update current state with parsed data
        if t in ('ULTRA', 'ALL'):
            f = data.get('front', -1)
            b = data.get('back', -1)
            if f >= 0:
                self._current.front_dist = f
            if b >= 0:
                self._current.rear_dist = b

        if t in ('ENC', 'ALL'):
            e1 = data.get('enc1')
            e2 = data.get('enc2')
            if e1 is not None:
                self._current.enc_left = e1
            if e2 is not None:
                self._current.enc_right = e2

        if t in ('LIMIT', 'ALL'):
            l1 = data.get('l1', -1)
            l2 = data.get('l2', -1)
            l3 = data.get('l3', -1)
            if l1 >= 0:
                self._current.limit_1 = l1
            if l2 >= 0:
                self._current.limit_2 = l2
            if l3 >= 0:
                self._current.limit_3 = l3

        # Only append records if recording
        if not self._recording:
            return

        # Create snapshot
        rec = TelemetryRecord(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            front_dist=self._current.front_dist,
            rear_dist=self._current.rear_dist,
            enc_left=self._current.enc_left,
            enc_right=self._current.enc_right,
            limit_1=self._current.limit_1,
            limit_2=self._current.limit_2,
            limit_3=self._current.limit_3,
            motor_status=self._current.motor_status,
            led_power=self._current.led_power,
            siren_light=self._current.siren_light,
            connection=self._current.connection,
        )

        self._records.append(rec)

        # Trim to max size
        if len(self._records) > self.MAX_RECORDS:
            self._records = self._records[-self.MAX_RECORDS:]

        self.record_added.emit(asdict(rec))

    # ── Data Access ─────────────────────────────────────────────────────

    def get_records(self) -> List[dict]:
        """Return all records as list of dicts."""
        return [asdict(r) for r in self._records]

    def get_current(self) -> dict:
        """Return current state snapshot."""
        return asdict(self._current)

    def clear(self):
        """Clear all recorded data."""
        self._records.clear()

    # ── Export ───────────────────────────────────────────────────────────

    def export_csv(self, filepath: str) -> bool:
        """Export all records to CSV file. Returns True on success."""
        try:
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)
                for rec in self._records:
                    writer.writerow([
                        rec.timestamp,
                        rec.front_dist,
                        rec.rear_dist,
                        rec.enc_left,
                        rec.enc_right,
                        rec.limit_1,
                        rec.limit_2,
                        rec.limit_3,
                        rec.motor_status,
                        rec.led_power,
                        rec.siren_light,
                        rec.connection,
                    ])
            return True
        except Exception:
            return False
