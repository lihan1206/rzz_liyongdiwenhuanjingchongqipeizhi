from datetime import timedelta

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, QSize


class StatusCard(QFrame):
    """设备运行状态卡片，含指示灯、名称、状态文字、运行时长"""

    _STYLE_SHEET = """
        StatusCard {
            background-color: #1e293b;
            border: 1px solid #334155;
            border-radius: 8px;
        }
        StatusCard:hover {
            border-color: #475569;
        }
    """

    _INDICATOR_RUNNING = """
        QLabel#indicator {
            background-color: #22c55e;
            border: 2px solid #16a34a;
            border-radius: 7px;
        }
    """
    _INDICATOR_STOPPED = """
        QLabel#indicator {
            background-color: #6b7280;
            border: 2px solid #4b5563;
            border-radius: 7px;
        }
    """
    _INDICATOR_FAULT = """
        QLabel#indicator {
            background-color: #ef4444;
            border: 2px solid #dc2626;
            border-radius: 7px;
        }
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_running = False
        self._is_fault = False
        self._duration_seconds = 0
        self._setup_ui()
        self.setStyleSheet(self._STYLE_SHEET)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # 指示灯
        self._indicator = QLabel()
        self._indicator.setObjectName("indicator")
        self._indicator.setFixedSize(QSize(14, 14))
        self._indicator.setStyleSheet(self._INDICATOR_STOPPED)
        layout.addWidget(self._indicator, alignment=Qt.AlignmentFlag.AlignVCenter)

        # 右侧信息区
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)

        self._name_label = QLabel("--")
        self._name_label.setStyleSheet(
            "color: #e2e8f0; font: bold 14px 'Microsoft YaHei';"
        )
        info_layout.addWidget(self._name_label)

        self._status_label = QLabel("停止")
        self._status_label.setStyleSheet(
            "color: #94a3b8; font: 12px 'Microsoft YaHei';"
        )
        info_layout.addWidget(self._status_label)

        self._duration_label = QLabel("00:00:00")
        self._duration_label.setStyleSheet(
            "color: #64748b; font: 11px 'Microsoft YaHei';"
        )
        info_layout.addWidget(self._duration_label)

        layout.addLayout(info_layout, stretch=1)

    def set_device_name(self, name: str):
        self._name_label.setText(name)

    def set_running(self, is_running: bool):
        self._is_running = is_running
        self._update_indicator()

    def set_fault(self, is_fault: bool):
        self._is_fault = is_fault
        self._update_indicator()

    def set_duration(self, seconds: int):
        self._duration_seconds = seconds
        td = timedelta(seconds=seconds)
        total_seconds = int(td.total_seconds())
        hours, remainder = divmod(total_seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        self._duration_label.setText(f"{hours:02d}:{minutes:02d}:{secs:02d}")

    def _update_indicator(self):
        if self._is_fault:
            self._indicator.setStyleSheet(self._INDICATOR_FAULT)
            self._status_label.setText("故障")
            self._status_label.setStyleSheet(
                "color: #ef4444; font: 12px 'Microsoft YaHei';"
            )
        elif self._is_running:
            self._indicator.setStyleSheet(self._INDICATOR_RUNNING)
            self._status_label.setText("运行中")
            self._status_label.setStyleSheet(
                "color: #22c55e; font: 12px 'Microsoft YaHei';"
            )
        else:
            self._indicator.setStyleSheet(self._INDICATOR_STOPPED)
            self._status_label.setText("停止")
            self._status_label.setStyleSheet(
                "color: #94a3b8; font: 12px 'Microsoft YaHei';"
            )
