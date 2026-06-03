"""
KT_ROBOT Serial Manager
Thread-safe serial communication with background reader thread.
Emits Qt signals for GUI updates.
"""

import threading
import time
import serial
import serial.tools.list_ports
from PySide6.QtCore import QObject, Signal


class SerialManager(QObject):
    """
    Manages serial port communication with STM32 via CH340 USB-UART.

    Signals:
        line_received(str): Emitted when a complete line is received from STM32.
        connection_changed(bool): Emitted when connection state changes.
        error_occurred(str): Emitted on serial errors.
    """
    line_received = Signal(str)
    connection_changed = Signal(bool)
    error_occurred = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._serial = None
        self._reader_thread = None
        self._running = False
        self._lock = threading.Lock()

    @staticmethod
    def list_ports():
        """Return list of available COM port names."""
        ports = serial.tools.list_ports.comports()
        return [p.device for p in sorted(ports)]

    @staticmethod
    def list_ports_detailed():
        """Return list of (device, description) tuples."""
        ports = serial.tools.list_ports.comports()
        return [(p.device, p.description) for p in sorted(ports)]

    @property
    def is_connected(self):
        return self._serial is not None and self._serial.is_open

    def connect(self, port, baudrate=115200):
        """Open serial connection and start reader thread."""
        if self.is_connected:
            self.disconnect()

        try:
            self._serial = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.1,
                write_timeout=1.0,
            )
            self._running = True
            self._reader_thread = threading.Thread(
                target=self._reader_loop, daemon=True, name="SerialReader"
            )
            self._reader_thread.start()
            self.connection_changed.emit(True)
            return True
        except serial.SerialException as e:
            self.error_occurred.emit(f"Connect failed: {e}")
            return False

    def disconnect(self):
        """Stop reader thread and close serial port."""
        self._running = False
        if self._reader_thread and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=2.0)
        self._reader_thread = None

        if self._serial:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None

        self.connection_changed.emit(False)

    def send(self, command):
        """
        Send a command string to STM32. Thread-safe.
        The command should already include trailing newline.
        Returns True if sent successfully.
        """
        if not self.is_connected:
            self.error_occurred.emit("Not connected")
            return False

        with self._lock:
            try:
                self._serial.write(command.encode('ascii'))
                self._serial.flush()
                return True
            except serial.SerialException as e:
                self.error_occurred.emit(f"Send failed: {e}")
                self._handle_disconnect()
                return False

    def _reader_loop(self):
        """Background thread: reads lines from serial port."""
        buffer = ""
        while self._running:
            try:
                if not self._serial or not self._serial.is_open:
                    break

                data = self._serial.read(256)
                if data:
                    text = data.decode('ascii', errors='replace')
                    buffer += text

                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        line = line.strip()
                        if line:
                            self.line_received.emit(line)

            except serial.SerialException:
                self._handle_disconnect()
                break
            except Exception:
                time.sleep(0.01)

    def _handle_disconnect(self):
        """Handle unexpected disconnection."""
        self._running = False
        if self._serial:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None
        self.connection_changed.emit(False)
        self.error_occurred.emit("Connection lost")

    def cleanup(self):
        """Call on application exit to ensure clean shutdown."""
        self.disconnect()
