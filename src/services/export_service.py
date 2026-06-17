import csv
from datetime import datetime

from src.database.db_manager import DatabaseManager


class ExportService:

    def __init__(self):
        self._db = DatabaseManager.instance()

    def export_temperature(self, start_time, end_time, filepath):
        records = self._db.query_temperatures(start_time, end_time)
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["时间", "通道", "温度(°C)"])
            for r in records:
                writer.writerow([r.recorded_at, r.channel, r.temperature])

    def export_operations(self, start_time, end_time, filepath):
        records = self._db.query_operation_logs(start_time, end_time)
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["时间", "操作人", "操作类型", "详情"])
            for r in records:
                writer.writerow([r.operated_at, r.username, r.action, r.detail or ""])

    def export_alarms(self, start_time, end_time, filepath):
        records = self._db.query_alarms(start_time, end_time)
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["时间", "报警类型", "级别", "内容", "状态", "确认人", "确认时间"])
            for r in records:
                writer.writerow([
                    r.created_at, r.alarm_type, r.alarm_level,
                    r.content, r.status, r.confirmed_by or "", r.confirmed_at or "",
                ])
