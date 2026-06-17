import sqlite3
import hashlib
from datetime import datetime, timedelta
from typing import Optional

from src.config import (
    DB_PATH, HISTORY_RETENTION_DAYS, ROLE_ADMIN, ROLE_OPERATOR, ROLE_OBSERVER,
    DEVICE_PUMP_INFLATE, DEVICE_PUMP_VACUUM, DEVICE_COMPRESSOR,
    DEFAULT_ACQUISITION_INTERVAL, DEFAULT_TEMP_UPPER_LIMIT, DEFAULT_TEMP_LOWER_LIMIT,
    DEFAULT_TARGET_TEMP, DEFAULT_VACUUM_TARGET, DEFAULT_VACUUM_ALARM,
    TEMP_CHANNELS,
)
from src.database.models import (
    User, TemperatureRecord, OperationLog, AlarmRecord, DeviceStatus, SystemConfig,
)


class DatabaseManager:
    _instance: Optional["DatabaseManager"] = None

    @classmethod
    def instance(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, db_path: str = DB_PATH):
        self._db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._init_tables()
        self._init_default_data()

    def _connect(self):
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

    def _init_tables(self):
        cursor = self._conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                real_name TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                is_enabled INTEGER NOT NULL DEFAULT 1,
                login_attempts INTEGER NOT NULL DEFAULT 0,
                lock_until TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS temperature_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel INTEGER NOT NULL,
                temperature REAL NOT NULL,
                recorded_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS operation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT,
                operated_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alarm_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alarm_type TEXT NOT NULL,
                alarm_level TEXT NOT NULL,
                content TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT '未确认',
                created_at TEXT NOT NULL,
                confirmed_at TEXT,
                confirmed_by TEXT,
                device_name TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS device_status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_name TEXT NOT NULL UNIQUE,
                is_running INTEGER NOT NULL DEFAULT 0,
                status_changed_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_key TEXT NOT NULL UNIQUE,
                config_value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 温度记录按时间和通道建索引，加速历史查询
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_temp_recorded_at
            ON temperature_records(recorded_at)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_temp_channel
            ON temperature_records(channel, recorded_at)
        """)

        # 告警按状态和创建时间建索引，加速未确认告警筛选
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_alarm_status
            ON alarm_records(status, created_at)
        """)

        # 操作日志按时间建索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_operation_operated_at
            ON operation_logs(operated_at)
        """)

        self._conn.commit()

    def _init_default_data(self):
        cursor = self._conn.cursor()

        # 仅在无用户时插入默认管理员
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            admin_hash = hashlib.sha256("admin123".encode("utf-8")).hexdigest()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role, real_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("admin", admin_hash, ROLE_ADMIN, "系统管理员", now, now),
            )

        # 仅在无设备记录时插入默认设备
        cursor.execute("SELECT COUNT(*) FROM device_status")
        if cursor.fetchone()[0] == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for name in [DEVICE_PUMP_INFLATE, DEVICE_PUMP_VACUUM, DEVICE_COMPRESSOR]:
                cursor.execute(
                    "INSERT INTO device_status (device_name, is_running, status_changed_at) VALUES (?, ?, ?)",
                    (name, 0, now),
                )

        # 仅在无配置时插入默认系统配置
        cursor.execute("SELECT COUNT(*) FROM system_config")
        if cursor.fetchone()[0] == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            defaults = [
                ("acquisition_interval", str(DEFAULT_ACQUISITION_INTERVAL)),
                ("temp_upper_limit", str(DEFAULT_TEMP_UPPER_LIMIT)),
                ("temp_lower_limit", str(DEFAULT_TEMP_LOWER_LIMIT)),
                ("target_temp", str(DEFAULT_TARGET_TEMP)),
                ("vacuum_target", str(DEFAULT_VACUUM_TARGET)),
                ("vacuum_alarm", str(DEFAULT_VACUUM_ALARM)),
                ("temp_channels", str(TEMP_CHANNELS)),
            ]
            for key, value in defaults:
                cursor.execute(
                    "INSERT INTO system_config (config_key, config_value, updated_at) VALUES (?, ?, ?)",
                    (key, value, now),
                )

        self._conn.commit()

        self._init_seed_data()

    def _init_seed_data(self):
        """首次运行时填充业务数据，使各功能模块有数据可验证"""
        cursor = self._conn.cursor()

        # 检查是否已有种子数据（以温度记录为标志）
        cursor.execute("SELECT COUNT(*) FROM temperature_records")
        if cursor.fetchone()[0] > 0:
            return

        now = datetime.now()

        # ---- 种子用户 ----
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] <= 1:
            created = (now - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
            op_hash = hashlib.sha256("operator123".encode("utf-8")).hexdigest()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role, real_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("zhangwei", op_hash, ROLE_OPERATOR, "张伟", created, created),
            )
            obs_hash = hashlib.sha256("observer123".encode("utf-8")).hexdigest()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role, real_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("liming", obs_hash, ROLE_OBSERVER, "李明", created, created),
            )
            op2_hash = hashlib.sha256("operator456".encode("utf-8")).hexdigest()
            cursor.execute(
                "INSERT INTO users (username, password_hash, role, real_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("wangfang", op2_hash, ROLE_OPERATOR, "王芳", (now - timedelta(days=15)).strftime("%Y-%m-%d %H:%M:%S"), (now - timedelta(days=15)).strftime("%Y-%m-%d %H:%M:%S")),
            )

        # ---- 温度记录：过去2小时，每30秒一条，4通道 ----
        base_temps = [-20.0, -18.5, -21.0, -19.5]
        interval_sec = 30
        total_minutes = 120
        total_points = total_minutes * 60 // interval_sec

        temp_batch = []
        for i in range(total_points):
            t = now - timedelta(seconds=(total_points - i) * interval_sec)
            ts = t.strftime("%Y-%m-%d %H:%M:%S")
            for ch in range(TEMP_CHANNELS):
                temp = round(base_temps[ch], 1)
                temp_batch.append((ch, temp, ts))

        cursor.executemany(
            "INSERT INTO temperature_records (channel, temperature, recorded_at) VALUES (?, ?, ?)",
            temp_batch,
        )

        # ---- 操作日志 ----
        op_logs = [
            ("admin", "登录系统", "管理员登录"),
            ("admin", "切换运行模式为自动", "系统启动后切换至自动模式"),
            ("zhangwei", "登录系统", "操作员登录"),
            ("zhangwei", "启动冷源压缩机", "舱内温度偏高，启动制冷"),
            ("zhangwei", "启动真空泵", "维持真空夹层压力"),
            ("admin", "设定目标温度-20.0°C", "根据工艺要求调整目标温度"),
            ("admin", "设定温度上限-10.0°C，下限-30.0°C", "调整报警范围"),
            ("zhangwei", "停止充气泵", "真空度已达标，停止充气"),
            ("liming", "登录系统", "观察员登录"),
            ("admin", "确认报警", "确认通道2温度超上限报警"),
            ("zhangwei", "切换运行模式为手动", "设备维护期间切换手动"),
            ("zhangwei", "停止冷源压缩机", "定期停机检查"),
            ("admin", "确认报警", "确认真空度异常报警"),
            ("wangfang", "登录系统", "操作员登录"),
            ("wangfang", "启动冷源压缩机", "维护结束，恢复制冷"),
            ("zhangwei", "切换运行模式为自动", "维护完成，恢复自动"),
            ("admin", "设定目标真空度50.0Pa", "调整真空度目标值"),
            ("zhangwei", "启动充气泵", "真空度过低，补充气体"),
            ("liming", "退出登录", ""),
            ("wangfang", "停止真空泵", "真空度已恢复至正常范围"),
        ]
        op_batch = []
        for idx, (user, action, detail) in enumerate(op_logs):
            t = now - timedelta(minutes=len(op_logs) - idx) * 5
            op_batch.append((user, action, detail, t.strftime("%Y-%m-%d %H:%M:%S")))
        cursor.executemany(
            "INSERT INTO operation_logs (username, action, detail, operated_at) VALUES (?, ?, ?, ?)",
            op_batch,
        )

        # ---- 报警记录 ----
        alarm_data = [
            ("温度超上限", "紧急", "通道2温度-9.8°C超过上限-10.0°C", "未确认",
             (now - timedelta(minutes=8)).strftime("%Y-%m-%d %H:%M:%S"), None, None, ""),
            ("真空度异常", "重要", "真空度112.5Pa超过报警阈值100.0Pa", "已确认",
             (now - timedelta(minutes=35)).strftime("%Y-%m-%d %H:%M:%S"),
             (now - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"), "admin", ""),
            ("设备故障", "重要", "冷源压缩机已停机", "已确认",
             (now - timedelta(minutes=55)).strftime("%Y-%m-%d %H:%M:%S"),
             (now - timedelta(minutes=50)).strftime("%Y-%m-%d %H:%M:%S"), "zhangwei", DEVICE_COMPRESSOR),
            ("舱门未关", "一般", "舱门处于开启状态", "已确认",
             (now - timedelta(hours=1, minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
             (now - timedelta(hours=1, minutes=5)).strftime("%Y-%m-%d %H:%M:%S"), "zhangwei", ""),
            ("温度超下限", "紧急", "通道3温度-30.5°C低于下限-30.0°C", "已确认",
             (now - timedelta(hours=1, minutes=40)).strftime("%Y-%m-%d %H:%M:%S"),
             (now - timedelta(hours=1, minutes=35)).strftime("%Y-%m-%d %H:%M:%S"), "admin", ""),
            ("真空度异常", "重要", "真空度105.2Pa超过报警阈值100.0Pa", "已确认",
             (now - timedelta(hours=2, minutes=20)).strftime("%Y-%m-%d %H:%M:%S"),
             (now - timedelta(hours=2, minutes=15)).strftime("%Y-%m-%d %H:%M:%S"), "admin", ""),
            ("设备故障", "重要", "真空泵已停机", "未确认",
             (now - timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M:%S"), None, None, DEVICE_PUMP_VACUUM),
            ("温度超上限", "紧急", "通道1温度-9.5°C超过上限-10.0°C", "未确认",
             (now - timedelta(minutes=12)).strftime("%Y-%m-%d %H:%M:%S"), None, None, ""),
            ("舱门未关", "一般", "舱门处于开启状态", "未确认",
             (now - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"), None, None, ""),
            ("通信异常", "重要", "串口通信中断，已切换至内置采集引擎", "已确认",
             (now - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"),
             (now - timedelta(hours=3) + timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S"), "admin", ""),
        ]
        alarm_batch = []
        for alarm_type, level, content, status, created, confirmed_at, confirmed_by, device in alarm_data:
            alarm_batch.append((alarm_type, level, content, status, created, confirmed_at, confirmed_by, device))
        cursor.executemany(
            "INSERT INTO alarm_records (alarm_type, alarm_level, content, status, created_at, confirmed_at, confirmed_by, device_name) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            alarm_batch,
        )

        # ---- 设备状态更新 ----
        cursor.execute(
            "UPDATE device_status SET is_running = 1, status_changed_at = ? WHERE device_name = ?",
            (int((now - timedelta(minutes=25)).timestamp()), DEVICE_COMPRESSOR),
        )
        cursor.execute(
            "UPDATE device_status SET is_running = 1, status_changed_at = ? WHERE device_name = ?",
            (int((now - timedelta(minutes=25)).timestamp()), DEVICE_PUMP_VACUUM),
        )

        self._conn.commit()

    def get_user_by_username(self, username: str) -> Optional[User]:
        cursor = self._conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return User(
            id=row["id"],
            username=row["username"],
            password_hash=row["password_hash"],
            role=row["role"],
            real_name=row["real_name"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            is_enabled=bool(row["is_enabled"]),
            login_attempts=row["login_attempts"],
            lock_until=row["lock_until"],
        )

    def create_user(self, user: User) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor = self._conn.execute(
            "INSERT INTO users (username, password_hash, role, real_name, created_at, updated_at, is_enabled) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user.username, user.password_hash, user.role, user.real_name, now, now, 1),
        )
        self._conn.commit()
        return cursor.lastrowid

    def update_user(self, user: User):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "UPDATE users SET password_hash=?, role=?, real_name=?, updated_at=?, is_enabled=? WHERE id=?",
            (user.password_hash, user.role, user.real_name, now, int(user.is_enabled), user.id),
        )
        self._conn.commit()

    def delete_user(self, user_id: int):
        self._conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        self._conn.commit()

    def list_users(self) -> list[User]:
        rows = self._conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [
            User(
                id=r["id"], username=r["username"], password_hash=r["password_hash"],
                role=r["role"], real_name=r["real_name"], created_at=r["created_at"],
                updated_at=r["updated_at"], is_enabled=bool(r["is_enabled"]),
                login_attempts=r["login_attempts"], lock_until=r["lock_until"],
            )
            for r in rows
        ]

    def increment_login_attempts(self, username: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "UPDATE users SET login_attempts = login_attempts + 1, updated_at = ? WHERE username = ?",
            (now, username),
        )
        self._conn.commit()

    def lock_user(self, username: str, lock_minutes: int):
        lock_until = (datetime.now() + timedelta(minutes=lock_minutes)).strftime("%Y-%m-%d %H:%M:%S")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "UPDATE users SET lock_until = ?, updated_at = ? WHERE username = ?",
            (lock_until, now, username),
        )
        self._conn.commit()

    def reset_login_attempts(self, username: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "UPDATE users SET login_attempts = 0, lock_until = NULL, updated_at = ? WHERE username = ?",
            (now, username),
        )
        self._conn.commit()

    # ---- 温度记录 ----

    def insert_temperature(self, channel: int, temperature: float):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "INSERT INTO temperature_records (channel, temperature, recorded_at) VALUES (?, ?, ?)",
            (channel, temperature, now),
        )
        self._conn.commit()

    def query_temperatures(self, start_time: str, end_time: str, channel: Optional[int] = None) -> list[TemperatureRecord]:
        if channel is not None:
            rows = self._conn.execute(
                "SELECT * FROM temperature_records WHERE channel = ? AND recorded_at BETWEEN ? AND ? ORDER BY recorded_at",
                (channel, start_time, end_time),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM temperature_records WHERE recorded_at BETWEEN ? AND ? ORDER BY recorded_at",
                (start_time, end_time),
            ).fetchall()
        return [
            TemperatureRecord(id=r["id"], channel=r["channel"], temperature=r["temperature"], recorded_at=r["recorded_at"])
            for r in rows
        ]

    def get_latest_temperatures(self) -> list[TemperatureRecord]:
        records = []
        for ch in range(TEMP_CHANNELS):
            row = self._conn.execute(
                "SELECT * FROM temperature_records WHERE channel = ? ORDER BY recorded_at DESC LIMIT 1",
                (ch,),
            ).fetchone()
            if row:
                records.append(
                    TemperatureRecord(id=row["id"], channel=row["channel"], temperature=row["temperature"], recorded_at=row["recorded_at"])
                )
        return records

    # ---- 操作日志 ----

    def insert_operation_log(self, username: str, action: str, detail: str = ""):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "INSERT INTO operation_logs (username, action, detail, operated_at) VALUES (?, ?, ?, ?)",
            (username, action, detail, now),
        )
        self._conn.commit()

    def query_operation_logs(self, start_time: str, end_time: str, username: Optional[str] = None) -> list[OperationLog]:
        if username:
            rows = self._conn.execute(
                "SELECT * FROM operation_logs WHERE username = ? AND operated_at BETWEEN ? AND ? ORDER BY operated_at DESC",
                (username, start_time, end_time),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM operation_logs WHERE operated_at BETWEEN ? AND ? ORDER BY operated_at DESC",
                (start_time, end_time),
            ).fetchall()
        return [
            OperationLog(id=r["id"], username=r["username"], action=r["action"], detail=r["detail"], operated_at=r["operated_at"])
            for r in rows
        ]

    # ---- 告警记录 ----

    def insert_alarm(self, alarm_type: str, alarm_level: str, content: str, device_name: str = ""):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "INSERT INTO alarm_records (alarm_type, alarm_level, content, status, created_at, device_name) VALUES (?, ?, ?, '未确认', ?, ?)",
            (alarm_type, alarm_level, content, now, device_name),
        )
        self._conn.commit()

    def confirm_alarm(self, alarm_id: int, confirmed_by: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "UPDATE alarm_records SET status = '已确认', confirmed_at = ?, confirmed_by = ? WHERE id = ?",
            (now, confirmed_by, alarm_id),
        )
        self._conn.commit()

    def query_alarms(self, start_time: str, end_time: str, status: Optional[str] = None) -> list[AlarmRecord]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM alarm_records WHERE status = ? AND created_at BETWEEN ? AND ? ORDER BY created_at DESC",
                (status, start_time, end_time),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM alarm_records WHERE created_at BETWEEN ? AND ? ORDER BY created_at DESC",
                (start_time, end_time),
            ).fetchall()
        return [
            AlarmRecord(
                id=r["id"], alarm_type=r["alarm_type"], alarm_level=r["alarm_level"],
                content=r["content"], status=r["status"], created_at=r["created_at"],
                confirmed_at=r["confirmed_at"], confirmed_by=r["confirmed_by"], device_name=r["device_name"],
            )
            for r in rows
        ]

    def get_unconfirmed_alarm_count(self) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) FROM alarm_records WHERE status = '未确认'"
        ).fetchone()
        return row[0]

    # ---- 设备状态 ----

    def get_device_status(self, device_name: str) -> Optional[DeviceStatus]:
        row = self._conn.execute(
            "SELECT * FROM device_status WHERE device_name = ?", (device_name,)
        ).fetchone()
        if row is None:
            return None
        return DeviceStatus(
            id=row["id"], device_name=row["device_name"],
            is_running=bool(row["is_running"]), status_changed_at=row["status_changed_at"],
        )

    def update_device_status(self, device_name: str, is_running: bool):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "UPDATE device_status SET is_running = ?, status_changed_at = ? WHERE device_name = ?",
            (int(is_running), now, device_name),
        )
        self._conn.commit()

    def list_device_status(self) -> list[DeviceStatus]:
        rows = self._conn.execute("SELECT * FROM device_status ORDER BY id").fetchall()
        return [
            DeviceStatus(
                id=r["id"], device_name=r["device_name"],
                is_running=bool(r["is_running"]), status_changed_at=r["status_changed_at"],
            )
            for r in rows
        ]

    # ---- 系统配置 ----

    def get_config(self, key: str) -> Optional[str]:
        row = self._conn.execute(
            "SELECT config_value FROM system_config WHERE config_key = ?", (key,)
        ).fetchone()
        return row["config_value"] if row else None

    def set_config(self, key: str, value: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute(
            "INSERT INTO system_config (config_key, config_value, updated_at) VALUES (?, ?, ?) ON CONFLICT(config_key) DO UPDATE SET config_value = ?, updated_at = ?",
            (key, value, now, value, now),
        )
        self._conn.commit()

    def get_all_configs(self) -> list[SystemConfig]:
        rows = self._conn.execute("SELECT * FROM system_config ORDER BY id").fetchall()
        return [
            SystemConfig(id=r["id"], config_key=r["config_key"], config_value=r["config_value"], updated_at=r["updated_at"])
            for r in rows
        ]

    # ---- 数据清理 ----

    def cleanup_expired_data(self, retention_days: int = HISTORY_RETENTION_DAYS):
        cutoff = (datetime.now() - timedelta(days=retention_days)).strftime("%Y-%m-%d %H:%M:%S")
        self._conn.execute("DELETE FROM temperature_records WHERE recorded_at < ?", (cutoff,))
        self._conn.execute("DELETE FROM operation_logs WHERE operated_at < ?", (cutoff,))
        # 已确认的告警才清理，未确认的保留
        self._conn.execute("DELETE FROM alarm_records WHERE status = '已确认' AND created_at < ?", (cutoff,))
        self._conn.commit()

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
