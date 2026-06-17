from dataclasses import dataclass, field
from typing import Optional


@dataclass
class User:
    id: Optional[int] = None
    username: str = ""
    password_hash: str = ""
    role: str = ""
    real_name: str = ""
    created_at: str = ""
    updated_at: str = ""
    is_enabled: bool = True
    login_attempts: int = 0
    lock_until: Optional[str] = None


@dataclass
class TemperatureRecord:
    id: Optional[int] = None
    channel: int = 0
    temperature: float = 0.0
    recorded_at: str = ""


@dataclass
class OperationLog:
    id: Optional[int] = None
    username: str = ""
    action: str = ""
    detail: str = ""
    operated_at: str = ""


@dataclass
class AlarmRecord:
    id: Optional[int] = None
    alarm_type: str = ""
    alarm_level: str = ""
    content: str = ""
    status: str = "未确认"
    created_at: str = ""
    confirmed_at: Optional[str] = None
    confirmed_by: Optional[str] = None
    device_name: str = ""


@dataclass
class DeviceStatus:
    id: Optional[int] = None
    device_name: str = ""
    is_running: bool = False
    status_changed_at: str = ""


@dataclass
class SystemConfig:
    id: Optional[int] = None
    config_key: str = ""
    config_value: str = ""
    updated_at: str = ""
