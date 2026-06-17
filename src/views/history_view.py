from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QDateTimeEdit, QFileDialog,
    QTabWidget,
)
from PyQt6.QtCore import QDateTime
from PyQt6.QtGui import QColor

from src.database.db_manager import DatabaseManager
from src.services.export_service import ExportService
from src.config import (
    ALARM_LEVEL_URGENT, ALARM_LEVEL_IMPORTANT, ALARM_LEVEL_NORMAL,
    ALARM_TYPE_TEMP_HIGH, ALARM_TYPE_TEMP_LOW, ALARM_TYPE_VACUUM,
    ALARM_TYPE_DEVICE, ALARM_TYPE_DOOR, ALARM_TYPE_COMM,
    TEMP_CHANNELS,
)

PAGE_SIZE = 100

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


class HistoryView(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = DatabaseManager.instance()
        self._export_svc = ExportService()

        # 各标签页分页状态
        self._temp_page = 0
        self._temp_records = []
        self._op_page = 0
        self._op_records = []
        self._alarm_page = 0
        self._alarm_records = []

        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)

        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_temp_tab(), "温度数据")
        self._tabs.addTab(self._build_op_tab(), "操作日志")
        self._tabs.addTab(self._build_alarm_tab(), "报警记录")
        root.addWidget(self._tabs)

    # ============================================================
    # 标签页1 - 温度数据
    # ============================================================

    def _build_temp_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # 筛选栏
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)

        filter_bar.addWidget(QLabel("通道选择:"))
        self._temp_ch_combo = QComboBox()
        channel_items = ["全部"] + [f"通道{i + 1}" for i in range(TEMP_CHANNELS)]
        self._temp_ch_combo.addItems(channel_items)
        self._temp_ch_combo.setMinimumWidth(90)
        filter_bar.addWidget(self._temp_ch_combo)

        filter_bar.addWidget(QLabel("开始时间:"))
        self._temp_start = QDateTimeEdit(QDateTime.currentDateTime().addDays(-1))
        self._temp_start.setCalendarPopup(True)
        self._temp_start.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        filter_bar.addWidget(self._temp_start)

        filter_bar.addWidget(QLabel("结束时间:"))
        self._temp_end = QDateTimeEdit(QDateTime.currentDateTime())
        self._temp_end.setCalendarPopup(True)
        self._temp_end.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        filter_bar.addWidget(self._temp_end)

        btn_query = QPushButton("查询")
        btn_query.clicked.connect(self._query_temps)
        filter_bar.addWidget(btn_query)

        filter_bar.addStretch()
        layout.addLayout(filter_bar)

        # 表格：时间、通道1~4
        self._temp_table = QTableWidget()
        self._temp_table.setColumnCount(TEMP_CHANNELS + 1)
        headers = ["时间"] + [f"通道{i + 1}(°C)" for i in range(TEMP_CHANNELS)]
        self._temp_table.setHorizontalHeaderLabels(headers)
        self._temp_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._temp_table.setAlternatingRowColors(True)
        self._temp_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._temp_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self._temp_table, stretch=1)

        # 底部栏
        bottom = QHBoxLayout()
        bottom.setSpacing(10)

        btn_export = QPushButton("导出CSV")
        btn_export.clicked.connect(self._export_temps)
        bottom.addWidget(btn_export)

        bottom.addStretch()

        self._temp_stats = QLabel()
        self._temp_stats.setStyleSheet("color: #94a3b8; font-size: 12px;")
        bottom.addWidget(self._temp_stats)

        self._temp_page_label = QLabel("0/0")
        self._temp_page_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        bottom.addWidget(self._temp_page_label)

        btn_prev = QPushButton("上一页")
        btn_prev.clicked.connect(self._temp_prev_page)
        bottom.addWidget(btn_prev)

        btn_next = QPushButton("下一页")
        btn_next.clicked.connect(self._temp_next_page)
        bottom.addWidget(btn_next)

        layout.addLayout(bottom)
        return page

    def _query_temps(self):
        start = self._temp_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._temp_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        ch_idx = self._temp_ch_combo.currentIndex()
        channel = None if ch_idx == 0 else ch_idx - 1

        raw = self._db.query_temperatures(start, end, channel)

        # 按时间戳分组，将同一时刻各通道温度合并为一行
        pivot = {}
        for r in raw:
            ts = r.recorded_at
            if ts not in pivot:
                pivot[ts] = [None] * TEMP_CHANNELS
            if 0 <= r.channel < TEMP_CHANNELS:
                pivot[ts][r.channel] = r.temperature

        # 按时间正序排列
        self._temp_records = sorted(pivot.items(), key=lambda x: x[0])
        self._temp_page = 0
        self._fill_temp_table()
        self._update_temp_stats()

    def _fill_temp_table(self):
        total = len(self._temp_records)
        start_idx = self._temp_page * PAGE_SIZE
        end_idx = min(start_idx + PAGE_SIZE, total)
        page_data = self._temp_records[start_idx:end_idx]

        self._temp_table.setRowCount(len(page_data))
        for row, (ts, temps) in enumerate(page_data):
            self._temp_table.setItem(row, 0, QTableWidgetItem(ts))
            for ch in range(TEMP_CHANNELS):
                val = temps[ch]
                text = f"{val:.1f}" if val is not None else "--"
                self._temp_table.setItem(row, ch + 1, QTableWidgetItem(text))

        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        self._temp_page_label.setText(f"{self._temp_page + 1}/{total_pages}")

    def _update_temp_stats(self):
        all_temps = []
        for _, temps in self._temp_records:
            for t in temps:
                if t is not None:
                    all_temps.append(t)
        if all_temps:
            self._temp_stats.setText(
                f"最高: {max(all_temps):.1f}°C | 最低: {min(all_temps):.1f}°C | 平均: {sum(all_temps) / len(all_temps):.1f}°C"
            )
        else:
            self._temp_stats.setText("暂无数据")

    def _temp_prev_page(self):
        if self._temp_page > 0:
            self._temp_page -= 1
            self._fill_temp_table()

    def _temp_next_page(self):
        total_pages = max(1, (len(self._temp_records) + PAGE_SIZE - 1) // PAGE_SIZE)
        if self._temp_page < total_pages - 1:
            self._temp_page += 1
            self._fill_temp_table()

    def _export_temps(self):
        start = self._temp_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._temp_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出温度数据", f"温度数据_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV文件 (*.csv)",
        )
        if filepath:
            self._export_svc.export_temperature(start, end, filepath)

    # ============================================================
    # 标签页2 - 操作日志
    # ============================================================

    def _build_op_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)

        filter_bar.addWidget(QLabel("操作人:"))
        self._op_user_combo = QComboBox()
        self._op_user_combo.setMinimumWidth(100)
        self._op_user_combo.setEditable(True)
        filter_bar.addWidget(self._op_user_combo)

        filter_bar.addWidget(QLabel("操作类型:"))
        self._op_type_combo = QComboBox()
        self._op_type_combo.addItems(["全部", "启动", "停止", "切换", "设定", "登录", "登出"])
        self._op_type_combo.setMinimumWidth(90)
        filter_bar.addWidget(self._op_type_combo)

        filter_bar.addWidget(QLabel("开始时间:"))
        self._op_start = QDateTimeEdit(QDateTime.currentDateTime().addDays(-1))
        self._op_start.setCalendarPopup(True)
        self._op_start.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        filter_bar.addWidget(self._op_start)

        filter_bar.addWidget(QLabel("结束时间:"))
        self._op_end = QDateTimeEdit(QDateTime.currentDateTime())
        self._op_end.setCalendarPopup(True)
        self._op_end.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        filter_bar.addWidget(self._op_end)

        btn_query = QPushButton("查询")
        btn_query.clicked.connect(self._query_ops)
        filter_bar.addWidget(btn_query)

        filter_bar.addStretch()
        layout.addLayout(filter_bar)

        self._op_table = QTableWidget()
        self._op_table.setColumnCount(4)
        self._op_table.setHorizontalHeaderLabels(["时间", "操作人", "操作类型", "操作详情"])
        self._op_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._op_table.setAlternatingRowColors(True)
        self._op_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._op_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self._op_table, stretch=1)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)

        btn_export = QPushButton("导出CSV")
        btn_export.clicked.connect(self._export_ops)
        bottom.addWidget(btn_export)

        bottom.addStretch()

        self._op_page_label = QLabel("0/0")
        self._op_page_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        bottom.addWidget(self._op_page_label)

        btn_prev = QPushButton("上一页")
        btn_prev.clicked.connect(self._op_prev_page)
        bottom.addWidget(btn_prev)

        btn_next = QPushButton("下一页")
        btn_next.clicked.connect(self._op_next_page)
        bottom.addWidget(btn_next)

        layout.addLayout(bottom)
        return page

    def _query_ops(self):
        start = self._op_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._op_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        username = self._op_user_combo.currentText().strip() or None

        records = self._db.query_operation_logs(start, end, username)

        type_filter = self._op_type_combo.currentText()
        if type_filter != "全部":
            records = [r for r in records if type_filter in r.action]

        self._op_records = records
        self._op_page = 0
        self._fill_op_table()

    def _fill_op_table(self):
        total = len(self._op_records)
        start_idx = self._op_page * PAGE_SIZE
        end_idx = min(start_idx + PAGE_SIZE, total)
        page_data = self._op_records[start_idx:end_idx]

        self._op_table.setRowCount(len(page_data))
        for row, rec in enumerate(page_data):
            self._op_table.setItem(row, 0, QTableWidgetItem(rec.operated_at))
            self._op_table.setItem(row, 1, QTableWidgetItem(rec.username))
            self._op_table.setItem(row, 2, QTableWidgetItem(rec.action))
            self._op_table.setItem(row, 3, QTableWidgetItem(rec.detail or ""))

        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        self._op_page_label.setText(f"{self._op_page + 1}/{total_pages}")

    def _op_prev_page(self):
        if self._op_page > 0:
            self._op_page -= 1
            self._fill_op_table()

    def _op_next_page(self):
        total_pages = max(1, (len(self._op_records) + PAGE_SIZE - 1) // PAGE_SIZE)
        if self._op_page < total_pages - 1:
            self._op_page += 1
            self._fill_op_table()

    def _export_ops(self):
        start = self._op_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._op_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出操作日志", f"操作日志_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV文件 (*.csv)",
        )
        if filepath:
            self._export_svc.export_operations(start, end, filepath)

    # ============================================================
    # 标签页3 - 报警记录
    # ============================================================

    def _build_alarm_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)

        filter_bar.addWidget(QLabel("报警级别:"))
        self._alarm_level_combo = QComboBox()
        self._alarm_level_combo.addItems(["全部", ALARM_LEVEL_URGENT, ALARM_LEVEL_IMPORTANT, ALARM_LEVEL_NORMAL])
        self._alarm_level_combo.setMinimumWidth(90)
        filter_bar.addWidget(self._alarm_level_combo)

        filter_bar.addWidget(QLabel("报警类型:"))
        self._alarm_type_combo = QComboBox()
        self._alarm_type_combo.addItems([
            "全部", ALARM_TYPE_TEMP_HIGH, ALARM_TYPE_TEMP_LOW,
            ALARM_TYPE_VACUUM, ALARM_TYPE_DEVICE, ALARM_TYPE_DOOR, ALARM_TYPE_COMM,
        ])
        self._alarm_type_combo.setMinimumWidth(110)
        filter_bar.addWidget(self._alarm_type_combo)

        filter_bar.addWidget(QLabel("状态:"))
        self._alarm_status_combo = QComboBox()
        self._alarm_status_combo.addItems(["全部", "未确认", "已确认"])
        self._alarm_status_combo.setMinimumWidth(80)
        filter_bar.addWidget(self._alarm_status_combo)

        filter_bar.addWidget(QLabel("开始时间:"))
        self._alarm_start = QDateTimeEdit(QDateTime.currentDateTime().addDays(-7))
        self._alarm_start.setCalendarPopup(True)
        self._alarm_start.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        filter_bar.addWidget(self._alarm_start)

        filter_bar.addWidget(QLabel("结束时间:"))
        self._alarm_end = QDateTimeEdit(QDateTime.currentDateTime())
        self._alarm_end.setCalendarPopup(True)
        self._alarm_end.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        filter_bar.addWidget(self._alarm_end)

        btn_query = QPushButton("查询")
        btn_query.clicked.connect(self._query_alarms)
        filter_bar.addWidget(btn_query)

        filter_bar.addStretch()
        layout.addLayout(filter_bar)

        self._alarm_table = QTableWidget()
        self._alarm_table.setColumnCount(8)
        self._alarm_table.setHorizontalHeaderLabels([
            "序号", "报警时间", "报警类型", "报警级别", "报警内容", "状态", "确认时间", "确认人",
        ])
        self._alarm_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._alarm_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self._alarm_table.setColumnWidth(0, 50)
        self._alarm_table.setAlternatingRowColors(True)
        self._alarm_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._alarm_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self._alarm_table, stretch=1)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)

        btn_export = QPushButton("导出CSV")
        btn_export.clicked.connect(self._export_alarms)
        bottom.addWidget(btn_export)

        bottom.addStretch()

        self._alarm_page_label = QLabel("0/0")
        self._alarm_page_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        bottom.addWidget(self._alarm_page_label)

        btn_prev = QPushButton("上一页")
        btn_prev.clicked.connect(self._alarm_prev_page)
        bottom.addWidget(btn_prev)

        btn_next = QPushButton("下一页")
        btn_next.clicked.connect(self._alarm_next_page)
        bottom.addWidget(btn_next)

        layout.addLayout(bottom)
        return page

    def _query_alarms(self):
        start = self._alarm_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._alarm_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")

        status_filter = self._alarm_status_combo.currentText()
        db_status = None if status_filter == "全部" else status_filter
        records = self._db.query_alarms(start, end, db_status)

        level_filter = self._alarm_level_combo.currentText()
        type_filter = self._alarm_type_combo.currentText()
        if level_filter != "全部":
            records = [r for r in records if r.alarm_level == level_filter]
        if type_filter != "全部":
            records = [r for r in records if r.alarm_type == type_filter]

        self._alarm_records = records
        self._alarm_page = 0
        self._fill_alarm_table()

    def _fill_alarm_table(self):
        total = len(self._alarm_records)
        start_idx = self._alarm_page * PAGE_SIZE
        end_idx = min(start_idx + PAGE_SIZE, total)
        page_data = self._alarm_records[start_idx:end_idx]

        self._alarm_table.setRowCount(len(page_data))
        for row, rec in enumerate(page_data):
            bg = _LEVEL_BG.get(rec.alarm_level, "#1e293b")
            fg = _LEVEL_FG.get(rec.alarm_level, "#e2e8f0")
            is_unconfirmed = rec.status == "未确认"

            items = [
                str(start_idx + row + 1),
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
                item.setBackground(QColor(bg))
                item.setForeground(QColor(fg))
                if is_unconfirmed:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self._alarm_table.setItem(row, col, item)

        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        self._alarm_page_label.setText(f"{self._alarm_page + 1}/{total_pages}")

    def _alarm_prev_page(self):
        if self._alarm_page > 0:
            self._alarm_page -= 1
            self._fill_alarm_table()

    def _alarm_next_page(self):
        total_pages = max(1, (len(self._alarm_records) + PAGE_SIZE - 1) // PAGE_SIZE)
        if self._alarm_page < total_pages - 1:
            self._alarm_page += 1
            self._fill_alarm_table()

    def _export_alarms(self):
        start = self._alarm_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end = self._alarm_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出报警记录", f"报警记录_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV文件 (*.csv)",
        )
        if filepath:
            self._export_svc.export_alarms(start, end, filepath)

    # ---- 公共方法 ----

    def refresh_operators(self):
        """刷新操作人下拉列表，从用户表获取"""
        self._op_user_combo.clear()
        self._op_user_combo.addItem("全部")
        users = self._db.list_users()
        for u in users:
            self._op_user_combo.addItem(u.username)
