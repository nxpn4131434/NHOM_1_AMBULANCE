"""
KT_ROBOT — Siren Sound Manager
Plays siren audio on the local computer via QMediaPlayer.
Falls back gracefully if multimedia backend is missing.
"""

import os

# Try importing multimedia — may not be available on all systems
MULTIMEDIA_AVAILABLE = False
try:
    from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
    MULTIMEDIA_AVAILABLE = True
except ImportError:
    pass

from PySide6.QtCore import QObject, Signal, QUrl


class SirenSoundManager(QObject):
    """
    Manages local siren sound playback.
    Separate from the hardware LED_MODE command — this is computer audio only.

    Signals:
        status_changed(bool): Emitted when siren starts/stops.
        warning(str): Emitted on non-critical errors (file missing, etc.)
    """
    status_changed = Signal(bool)
    warning = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._playing = False
        self._player = None
        self._audio_output = None
        self._available = False

        if not MULTIMEDIA_AVAILABLE:
            self.warning.emit("QtMultimedia not available — siren sound disabled")
            return

        # Locate sound file
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates = [
            os.path.join(base, "assets", "siren.mp3"),
            os.path.join(base, "assets", "siren.wav"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "..", "assets", "siren.mp3"),
        ]
        # Also check gui/assets
        gui_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates.append(os.path.join(gui_dir, "gui", "assets", "siren.mp3"))
        # Check relative to the gui folder itself
        gui_folder = os.path.dirname(os.path.abspath(__file__))
        candidates.append(os.path.join(gui_folder, "..", "assets", "siren.mp3"))
        candidates.append(os.path.join(gui_folder, "..", "assets", "siren.wav"))

        sound_path = None
        for c in candidates:
            if os.path.isfile(c):
                sound_path = os.path.abspath(c)
                break

        if not sound_path:
            self.warning.emit(
                "Siren sound file not found (assets/siren.mp3). "
                "Place a siren audio file in the assets/ folder."
            )
            # Still create player — user might add file later
            self._init_player(None)
            return

        self._init_player(sound_path)

    def _init_player(self, path):
        """Initialize the QMediaPlayer."""
        if not MULTIMEDIA_AVAILABLE:
            return
        try:
            self._player = QMediaPlayer(self)
            self._audio_output = QAudioOutput(self)
            self._audio_output.setVolume(0.7)
            self._player.setAudioOutput(self._audio_output)
            if path:
                self._player.setSource(QUrl.fromLocalFile(path))
                self._available = True
            # Loop: restart when finished
            self._player.mediaStatusChanged.connect(self._on_status_changed)
        except Exception as e:
            self.warning.emit(f"Siren player init failed: {e}")
            self._available = False

    def _on_status_changed(self, status):
        """Restart playback for looping."""
        if not MULTIMEDIA_AVAILABLE:
            return
        try:
            if (self._playing and
                    status == QMediaPlayer.MediaStatus.EndOfMedia):
                self._player.setPosition(0)
                self._player.play()
        except Exception:
            pass

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def is_available(self) -> bool:
        return self._available and MULTIMEDIA_AVAILABLE

    def start(self):
        """Start siren sound playback."""
        if not self._available or not self._player:
            self.warning.emit("Siren sound not available")
            return
        try:
            self._player.setPosition(0)
            self._player.play()
            self._playing = True
            self.status_changed.emit(True)
        except Exception as e:
            self.warning.emit(f"Siren play error: {e}")

    def stop(self):
        """Stop siren sound playback."""
        if self._player:
            try:
                self._player.stop()
            except Exception:
                pass
        self._playing = False
        self.status_changed.emit(False)

    def toggle(self):
        """Toggle siren on/off."""
        if self._playing:
            self.stop()
        else:
            self.start()

    def set_volume(self, vol: float):
        """Set volume 0.0 – 1.0."""
        if self._audio_output:
            try:
                self._audio_output.setVolume(max(0.0, min(1.0, vol)))
            except Exception:
                pass

    def cleanup(self):
        """Stop and release resources."""
        self.stop()
        if self._player:
            try:
                self._player.setSource(QUrl())
            except Exception:
                pass
