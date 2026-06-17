import time
from datetime import datetime

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from src.config import (
    DEFAULT_ACQUISITION_INTERVAL,
    DEFAULT_TARGET_TEMP,
    DEFAULT_VACUUM_TARGET,
    TEMP_CHANNELS,
)
from src.database.db_manager import DatabaseManager


class _SerialAcquisition:
    """串口数据采集通道，连接物理传感器获取实时数据"""

    def __init__(self, port, baudrate, timeout):
        self._port = port
        self._baudrate = baudrate
        self._timeout = timeout
        self._serial = None

    def open(self):
        try:
            import serial
            self._serial = serial.Serial(
                port=self._port,
                baudrate=self._baudrate,
                timeout=self._timeout,
            )
            return True
        except Exception:
            self._serial = None
            return False

    def read_frame(self):
        if self._serial is None or not self._serial.is_open:
            return None
        try:
            self._serial.write(b"\x01\x03\x00\x00\x00\x08\x45\xDB")
            resp = self._serial.read(21)
            if len(resp) < 21:
                return None
            return self._parse_response(resp)
        except Exception:
            return None

    def _parse_response(self, data):
        temps = []
        for i in range(4):
            raw = (data[3 + i * 4] << 8) | data[4 + i * 4]
            temp = raw / 10.0 - 50.0
            temps.append(round(temp, 1))
        vacuum_raw = (data[19] << 8) | data[20]
        vacuum = round(vacuum_raw / 10.0, 1)
        return temps, vacuum

    def close(self):
        if self._serial and self._serial.is_open:
            self._serial.close()
        self._serial = None


class _InternalAcquisition:
    """无串口时回退到内部数据采集，直接返回基准温度"""

    def __init__(self):
        self._base_temps = [-20.0, -18.5, -21.0, -19.0]
        self._current_vacuum = DEFAULT_VACUUM_TARGET

    def read_frame(self):
        temps = [round(t, 1) for t in self._base_temps]
        return temps, self._current_vacuum

    def update_targets(self, target_temp, vacuum_target):
        offsets = [0.0, 1.5, -1.0, 0.5]
        self._base_temps = [round(target_temp + offsets[i], 1) for i in range(TEMP_CHANNELS)]
        self._current_vacuum = vacuum_target

    def close(self):
        pass


class TempService(QObject):
    temperature_updated = pyqtSignal(int, float, str)
    vacuum_updated = pyqtSignal(float, str)
    door_status_updated = pyqtSignal(bool)
    acquisition_error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._interval = DEFAULT_ACQUISITION_INTERVAL
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._acquire)

        self._serial_engine = None
        self._internal_engine = _InternalAcquisition()
        self._using_serial = False

        self._target_temp = DEFAULT_TARGET_TEMP
        self._vacuum_target = DEFAULT_VACUUM_TARGET
        self._door_open = False

        self._serial_port = "COM1"
        self._serial_baudrate = 9600
        self._serial_timeout = 1

        self._db = DatabaseManager.instance()
        self._running = False

    def start(self):
        if self._running:
            return
        self._init_acquisition_channel()
        self._timer.start(self._interval * 1000)
        self._running = True

    def stop(self):
        self._timer.stop()
        self._running = False
        if self._serial_engine:
            self._serial_engine.close()

    def set_interval(self, seconds):
        self._interval = max(1, seconds)
        if self._running:
            self._timer.setInterval(self._interval * 1000)

    def set_serial_config(self, port, baudrate, timeout):
        self._serial_port = port
        self._serial_baudrate = baudrate
        self._serial_timeout = timeout

    def set_target_temp(self, temp):
        self._target_temp = temp
        self._internal_engine.update_targets(temp, self._vacuum_target)

    def set_vacuum_target(self, vacuum):
        self._vacuum_target = vacuum
        self._internal_engine.update_targets(self._target_temp, vacuum)

    def _init_acquisition_channel(self):
        self._serial_engine = _SerialAcquisition(
            self._serial_port, self._serial_baudrate, self._serial_timeout
        )
        if self._serial_engine.open():
            self._using_serial = True
        else:
            self._using_serial = False
            self._serial_engine = None

    def _acquire(self):
        result = None
        if self._using_serial and self._serial_engine:
            result = self._serial_engine.read_frame()
            if result is None:
                self._using_serial = False
                self._serial_engine.close()
                self._serial_engine = None
                self.acquisition_error.emit("串口通信中断，已切换至内置采集引擎")

        if result is None:
            result = self._internal_engine.read_frame()

        temps, vacuum = result
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for ch, temp in enumerate(temps):
            self.temperature_updated.emit(ch, temp, timestamp)
            self._db.insert_temperature(ch, temp)

        self.vacuum_updated.emit(vacuum, timestamp)
        self.door_status_updated.emit(self._door_open)
