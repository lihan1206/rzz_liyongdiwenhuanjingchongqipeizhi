import os
import uuid
from datetime import datetime

from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QSoundEffect

from src.config import (
    ALARM_LEVEL_IMPORTANT,
    ALARM_LEVEL_NORMAL,
    ALARM_LEVEL_URGENT,
    ALARM_TYPE_COMM,
    ALARM_TYPE_DEVICE,
    ALARM_TYPE_DOOR,
    ALARM_TYPE_TEMP_HIGH,
    ALARM_TYPE_TEMP_LOW,
    ALARM_TYPE_VACUUM,
    DEFAULT_TEMP_LOWER_LIMIT,
    DEFAULT_TEMP_UPPER_LIMIT,
    DEFAULT_VACUUM_ALARM,
)
from src.database.db_manager import DatabaseManager


class AlarmRecord:
    def __init__(self, alarm_type, level, message):
        self.id = str(uuid.uuid4())
        self.alarm_type = alarm_type
        self.level = level
        self.message = message
        self.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.confirmed = False
        self.confirmed_by = None
        self.confirmed_at = None


class AlarmService(QObject):
    alarm_triggered = pyqtSignal(object)
    alarm_confirmed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_alarms = {}
        self._temp_upper = DEFAULT_TEMP_UPPER_LIMIT
        self._temp_lower = DEFAULT_TEMP_LOWER_LIMIT
        self._vacuum_alarm = DEFAULT_VACUUM_ALARM

        self._db = DatabaseManager.instance()

        self._sound = QSoundEffect()
        self._sound.setVolume(0.8)

    def set_temp_limits(self, upper, lower):
        self._temp_upper = upper
        self._temp_lower = lower

    def set_vacuum_alarm(self, vacuum):
        self._vacuum_alarm = vacuum

    def check_alarms(self, current_temps, vacuum, device_statuses, door_open):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for ch, temp in current_temps.items():
            if temp > self._temp_upper:
                self._try_trigger(
                    f"{ALARM_TYPE_TEMP_HIGH}_CH{ch}",
                    ALARM_LEVEL_URGENT,
                    f"通道{ch}温度{temp}°C超过上限{self._temp_upper}°C",
                    now,
                )
            elif temp < self._temp_lower:
                self._try_trigger(
                    f"{ALARM_TYPE_TEMP_LOW}_CH{ch}",
                    ALARM_LEVEL_URGENT,
                    f"通道{ch}温度{temp}°C低于下限{self._temp_lower}°C",
                    now,
                )

        if vacuum > self._vacuum_alarm:
            self._try_trigger(
                ALARM_TYPE_VACUUM,
                ALARM_LEVEL_IMPORTANT,
                f"真空度{vacuum}Pa超过报警阈值{self._vacuum_alarm}Pa",
                now,
            )

        # 设备运行中但状态异常视为故障
        for name, running in device_statuses.items():
            fault_key = f"{ALARM_TYPE_DEVICE}_{name}"
            if not running:
                self._try_trigger(
                    fault_key,
                    ALARM_LEVEL_IMPORTANT,
                    f"{name}已停机",
                    now,
                )

        if door_open:
            self._try_trigger(
                ALARM_TYPE_DOOR,
                ALARM_LEVEL_NORMAL,
                "舱门处于开启状态",
                now,
            )

    def confirm_alarm(self, alarm_id, username):
        if alarm_id in self._active_alarms:
            record = self._active_alarms[alarm_id]
            record.confirmed = True
            record.confirmed_by = username
            record.confirmed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._db.confirm_alarm(int(alarm_id), username)
            del self._active_alarms[alarm_id]
            self.alarm_confirmed.emit(alarm_id)

    def get_active_alarms(self):
        return list(self._active_alarms.values())

    def _try_trigger(self, alarm_key, level, message, timestamp):
        # 同一报警类型未确认前不重复触发
        if alarm_key in self._active_alarms:
            return

        record = AlarmRecord(alarm_key, level, message)
        self._active_alarms[alarm_key] = record
        self._db.insert_alarm(
            record.alarm_type, record.level, record.message
        )
        self.alarm_triggered.emit(record)
        self._sound.play()
