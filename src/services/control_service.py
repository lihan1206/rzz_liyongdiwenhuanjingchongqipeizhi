from datetime import datetime

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from src.config import (
    DEFAULT_TARGET_TEMP,
    DEFAULT_TEMP_LOWER_LIMIT,
    DEFAULT_TEMP_UPPER_LIMIT,
    DEFAULT_VACUUM_ALARM,
    DEFAULT_VACUUM_TARGET,
    DEVICE_COMPRESSOR,
    DEVICE_PUMP_INFLATE,
    DEVICE_PUMP_VACUUM,
    MODE_AUTO,
    MODE_MANUAL,
)
from src.database.db_manager import DatabaseManager


class ControlService(QObject):
    device_status_changed = pyqtSignal(str, bool)
    mode_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = MODE_AUTO
        self._username = "system"
        self._devices = {
            DEVICE_PUMP_INFLATE: False,
            DEVICE_PUMP_VACUUM: False,
            DEVICE_COMPRESSOR: False,
        }
        self._target_temp = DEFAULT_TARGET_TEMP
        self._temp_upper = DEFAULT_TEMP_UPPER_LIMIT
        self._temp_lower = DEFAULT_TEMP_LOWER_LIMIT
        self._vacuum_target = DEFAULT_VACUUM_TARGET
        self._vacuum_alarm = DEFAULT_VACUUM_ALARM

        self._current_temps = {}
        self._current_vacuum = DEFAULT_VACUUM_TARGET

        self._auto_timer = QTimer(self)
        self._auto_timer.setInterval(3000)
        self._auto_timer.timeout.connect(self._auto_regulate)

        self._db = DatabaseManager.instance()

    def set_username(self, username):
        self._username = username

    def set_mode(self, mode):
        if mode == self._mode:
            return
        self._mode = mode
        if mode == MODE_AUTO:
            self._auto_timer.start()
        else:
            self._auto_timer.stop()
        self.mode_changed.emit(mode)
        self._log_operation(f"切换运行模式为{mode}")

    def control_device(self, device_name, start):
        if device_name not in self._devices:
            return
        if self._devices[device_name] == start:
            return
        self._devices[device_name] = start
        self.device_status_changed.emit(device_name, start)
        action = "启动" if start else "停止"
        self._log_operation(f"{action}{device_name}")

    def set_target_temp(self, temp):
        self._target_temp = temp
        self._log_operation(f"设定目标温度{temp}°C")

    def set_temp_limits(self, upper, lower):
        self._temp_upper = upper
        self._temp_lower = lower
        self._log_operation(f"设定温度上限{upper}°C，下限{lower}°C")

    def set_vacuum_target(self, vacuum):
        self._vacuum_target = vacuum
        self._log_operation(f"设定目标真空度{vacuum}Pa")

    def set_vacuum_alarm(self, vacuum):
        self._vacuum_alarm = vacuum
        self._log_operation(f"设定真空度报警阈值{vacuum}Pa")

    def update_current_temps(self, channel, temp):
        self._current_temps[channel] = temp

    def update_current_vacuum(self, vacuum):
        self._current_vacuum = vacuum

    def get_device_status(self):
        return dict(self._devices)

    def get_mode(self):
        return self._mode

    def _auto_regulate(self):
        if self._mode != MODE_AUTO:
            return

        if not self._current_temps:
            return

        avg_temp = sum(self._current_temps.values()) / len(self._current_temps)
        vacuum = self._current_vacuum

        # 温度超上限：制冷+维持真空
        if avg_temp > self._temp_upper:
            self._ensure_device(DEVICE_COMPRESSOR, True)
            self._ensure_device(DEVICE_PUMP_VACUUM, True)
            self._ensure_device(DEVICE_PUMP_INFLATE, False)
            return

        # 温度超下限：停止制冷，充气降压
        if avg_temp < self._temp_lower:
            self._ensure_device(DEVICE_COMPRESSOR, False)
            self._ensure_device(DEVICE_PUMP_INFLATE, True)
            self._ensure_device(DEVICE_PUMP_VACUUM, False)
            return

        # 温度正常范围内，按真空度调节
        if vacuum > self._vacuum_alarm:
            self._ensure_device(DEVICE_PUMP_VACUUM, True)
            self._ensure_device(DEVICE_PUMP_INFLATE, False)
        elif vacuum < self._vacuum_target * 0.5:
            self._ensure_device(DEVICE_PUMP_INFLATE, True)
            self._ensure_device(DEVICE_PUMP_VACUUM, False)
        else:
            self._ensure_device(DEVICE_PUMP_VACUUM, False)
            self._ensure_device(DEVICE_PUMP_INFLATE, False)

    def _ensure_device(self, device_name, running):
        if self._devices[device_name] != running:
            self._devices[device_name] = running
            self.device_status_changed.emit(device_name, running)

    def _log_operation(self, action):
        self._db.insert_operation_log(self._username, action)
