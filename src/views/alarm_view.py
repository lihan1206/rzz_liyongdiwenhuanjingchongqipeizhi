from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QDateTimeEdit, QFileDialog,
)
from PyQt6.QtCore import Qt, QDateTime
from PyQt6.QtGui import QColor

from src.database.db_manager import DatabaseManager
from src.services.export_service import ExportService
from src.config import (
    ALARM_LEVEL_URGENT, ALARM_LEVEL_IMPORTANT, ALARM_LEVEL_NORMAL,
    ALARM_TYPE_TEMP_HIGH, ALARM_TYPE_TEMP_LOW, ALARM_TYPE_VACUUM,
    ALARM_TYPE_DEVICE, ALARM_TYPE_DOOR, ALARM_TYPE_COMM,
)

_LEVEL_BG = {
    ALARM_LEVEL_URGENT: "#3b1a1a",
    ALARM_LEVEL_IMPORTANT: "#3b2a1a",
    ALARM_LEVEL_NORMAL: "#3b3a1a",
}

_LEVEL_FG = {
    ALARM_LEVEL_URGENT: "#fca5a5",
    ALARM_LEVEL_IMPORTANT: "#fdba74",
    ALARM_LEVEL_NORMAL: "#fde68a",
}


class AlarmView(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = DatabaseManager.instance()
        self._export_svc = ExportService()
        self._filtered_records = []
        self._current_user = ""
        self._setup_ui()

    def set_current_user(self, username: str):
        self._current_user = username

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        root.addLayout(self._build_filter_bar())
        root.addWidget(self._build_table(), stretch=1)
        root.addLayout(self._build_action_bar())

    # ---- 筛选条件栏 ----

    def _build_filter_bar(self):
        layout = QHBoxLayout()
        layout.setSpacing(10)

        layout.addWidget(QLabel("报警级别:"))
        self._level_combo = QComboBox()
        self._level_combo.addItems(["全部", ALARM_LEVEL_URGENT, ALARM_LEVEL_IMPORTANT, ALARM_LEVEL_NORMAL])
        self._level_combo.setMinimumWidth(90)
        layout.addWidget(self._level_combo)

        layout.addWidget(QLabel("报警类型:"))
        self._type_combo = QComboBox()
        self._type_combo.addItems([
            "全部", ALARM_TYPE_TEMP_HIGH, ALARM_TYPE_TEMP_LOW,
            ALARM_TYPE_VACUUM, ALARM_TYPE_DEVICE, ALARM_TYPE_DOOR, ALARM_TYPE_COMM,
        ])
        self._type_combo.setMinimumWidth(110)
        layout.addWidget(self._type_combo)

        layout.addWidget(QLabel("状态:"))
        self._status_combo = QComboBox()
        self._status_combo.addItems(["全部", "未确认", "已确认"])
        self._status_combo.setMinimumWidth(80)
        layout.addWidget(self._status_combo)

        layout.addWidget(QLabel("开始时间:"))
        self._start_dt = QDateTimeEdit(QDateTime.currentDateTime().addDays(-7))
        self._start_dt.setCalendarPopup(True)
        self._start_dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        layout.addWidget(self._start_dt)

        layout.addWidget(QLabel("结束时间:"))
        self._end_dt = QDateTimeEdit(QDateTime.currentDateTime())
        self._end_dt.setCalendarPopup(True)
        self._end_dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        layout.addWidget(self._end_dt)

        btn_query = QPushButton("查询")
        btn_query.clicked.connect(self.load_alarms)
        layout.addWidget(btn_query)

        btn_reset = QPushButton("重置")
        btn_reset.clicked.connect(self._reset_filters)
        layout.addWidget(btn_reset)

        layout.addStretch()
        return layout

    # ---- 报警记录表格 ----

    def _build_table(self):
        self._table = QTableWidget()
        self._table.setColumnCount(8)
        self._table.setHorizontalHeaderLabels([
            "序号", "报警时间", "报警类型", "报警级别", "报警内容", "状态", "确认时间", "确认人",
        ])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(0, 50)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.setSortingEnabled(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        return self._table

    # ---- 操作栏 ----

    def _build_action_bar(self):
        layout = QHBoxLayout()
        layout.setSpacing(10)

        btn_confirm = QPushButton("确认选中报警")
        btn_confirm.clicked.connect(self.confirm_selected)
        layout.addWidget(btn_confirm)

        btn_batch = QPushButton("批量确认")
        btn_batch.clicked.connect(self.confirm_all_visible)
        layout.addWidget(btn_batch)

        btn_export = QPushButton("导出")
        btn_export.clicked.connect(self.export_alarms)
        layout.addWidget(btn_export)

        layout.addStretch()

        self._stats_label = QLabel()
        self._stats_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout.addWidget(self._stats_label)

        return layout

    # ---- 公共方法 ----

    def load_alarms(self):
        start = self._start_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._end_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss")

        level_filter = self._level_combo.currentText()
        type_filter = self._type_combo.currentText()
        status_filter = self._status_combo.currentText()

        db_status = None if status_filter == "全部" else status_filter
        records = self._db.query_alarms(start, end, db_status)

        # 数据库查询仅支持状态筛选，级别和类型在应用层过滤
        if level_filter != "全部":
            records = [r for r in records if r.alarm_level == level_filter]
        if type_filter != "全部":
            records = [r for r in records if r.alarm_type == type_filter]

        self._filtered_records = records
        self._fill_table(records)
        self._update_stats(records)

    def confirm_selected(self):
        if not self._current_user:
            return
        rows = set()
        for idx in self._table.selectionModel().selectedRows():
            rows.add(idx.row())
        if not rows:
            return

        confirmed_count = 0
        for row in sorted(rows, reverse=True):
            if row < len(self._filtered_records):
                record = self._filtered_records[row]
                if record.status == "未确认":
                    self._db.confirm_alarm(record.id, self._current_user)
                    confirmed_count += 1

        if confirmed_count > 0:
            self.load_alarms()

    def confirm_all_visible(self):
        if not self._current_user:
            return
        confirmed_count = 0
        for record in self._filtered_records:
            if record.status == "未确认":
                self._db.confirm_alarm(record.id, self._current_user)
                confirmed_count += 1

        if confirmed_count > 0:
            self.load_alarms()

    def export_alarms(self):
        start = self._start_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._end_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出报警记录", f"报警记录_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV文件 (*.csv)",
        )
        if filepath:
            self._export_svc.export_alarms(start, end, filepath)

    def on_alarm_triggered(self, alarm_record):
        # 当前筛选条件与新报警匹配时自动刷新
        self.load_alarms()

    # ---- 内部方法 ----

    def _reset_filters(self):
        self._level_combo.setCurrentIndex(0)
        self._type_combo.setCurrentIndex(0)
        self._status_combo.setCurrentIndex(0)
        self._start_dt.setDateTime(QDateTime.currentDateTime().addDays(-7))
        self._end_dt.setDateTime(QDateTime.currentDateTime())
        self.load_alarms()

    def _fill_table(self, records):
        self._table.setRowCount(len(records))
        for row, rec in enumerate(records):
            bg = _LEVEL_BG.get(rec.alarm_level, "#1e293b")
            fg = _LEVEL_FG.get(rec.alarm_level, "#e2e8f0")
            is_unconfirmed = rec.status == "未确认"

            items = [
                str(row + 1),
                rec.created_at,
                rec.alarm_type,
                rec.alarm_level,
                rec.content,
                rec.status,
                rec.confirmed_at or "",
                rec.confirmed_by or "",
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, rec.id)

                # 行背景色按报警级别区分，便于快速识别严重程度
                item.setBackground(QColor(bg))
                item.setForeground(QColor(fg))

                if is_unconfirmed:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)

                self._table.setItem(row, col, item)

    def _update_stats(self, records):
        urgent = sum(1 for r in records if r.alarm_level == ALARM_LEVEL_URGENT)
        important = sum(1 for r in records if r.alarm_level == ALARM_LEVEL_IMPORTANT)
        normal = sum(1 for r in records if r.alarm_level == ALARM_LEVEL_NORMAL)
        self._stats_label.setText(
            f"筛选结果: 紧急 {urgent} | 重要 {important} | 一般 {normal} | 共 {len(records)} 条"
        )
