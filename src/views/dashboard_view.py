from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QGridLayout, QSizePolicy,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QColor

from src.widgets.gauge_widget import GaugeWidget
from src.widgets.chart_widget import ChartWidget
from src.widgets.status_card import StatusCard
from src.config import (
    TEMP_CHANNELS,
    DEVICE_PUMP_INFLATE,
    DEVICE_PUMP_VACUUM,
    DEVICE_COMPRESSOR,
    MODE_AUTO,
    MODE_MANUAL,
    DEFAULT_TEMP_UPPER_LIMIT,
    DEFAULT_TEMP_LOWER_LIMIT,
)


# 指标卡片左侧竖条配色
_ACCENT_TEMP = "#00b4d8"
_ACCENT_VACUUM = "#a78bfa"
_ACCENT_DOOR = "#fbbf24"
_ACCENT_MODE = "#22c55e"
_ACCENT_ALARM = "#ef4444"

_CARD_STYLE = """
    QFrame {{
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 8px;
        border-left: 4px solid {color};
    }}
    QFrame:hover {{
        border-color: #475569;
    }}
"""


class _MetricCard(QFrame):
    """顶部关键指标卡片，左侧彩色竖条标识类别"""

    def __init__(self, accent_color: str, parent=None):
        super().__init__(parent)
        self.setStyleSheet(_CARD_STYLE.format(color=accent_color))
        self.setFixedHeight(90)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 10, 16, 10)
        layout.setSpacing(4)

        self._title_label = QLabel("--")
        self._title_label.setStyleSheet(
            "color: #94a3b8; font: 12px 'Microsoft YaHei';"
        )
        layout.addWidget(self._title_label)

        self._value_label = QLabel("--")
        self._value_label.setStyleSheet(
            "color: #f1f5f9; font: bold 28px 'Microsoft YaHei';"
        )
        layout.addWidget(self._value_label)

    def set_title(self, text: str):
        self._title_label.setText(text)

    def set_value(self, text: str, color: str = "#f1f5f9"):
        self._value_label.setText(text)
        self._value_label.setStyleSheet(
            f"color: {color}; font: bold 28px 'Microsoft YaHei';"
        )


class DashboardView(QWidget):
    """实时监控仪表盘，汇聚温度、真空度、设备状态等核心运行数据"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel_temps = {}
        self._alarm_count = 0
        self._current_mode = MODE_AUTO
        self._device_start_times = {
            DEVICE_PUMP_INFLATE: None,
            DEVICE_PUMP_VACUUM: None,
            DEVICE_COMPRESSOR: None,
        }
        self._gauges = []
        self._device_cards = {}

        self._duration_timer = QTimer(self)
        self._duration_timer.setInterval(1000)
        self._duration_timer.timeout.connect(self.update_device_durations)

        self.setup_ui()
        self._duration_timer.start()

    def setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # -- 顶部：关键指标卡片 --
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        self._card_avg_temp = _MetricCard(_ACCENT_TEMP)
        self._card_avg_temp.set_title("保温舱平均温度")
        self._card_avg_temp.set_value("-- \u2103")
        top_row.addWidget(self._card_avg_temp)

        self._card_vacuum = _MetricCard(_ACCENT_VACUUM)
        self._card_vacuum.set_title("真空度")
        self._card_vacuum.set_value("-- Pa")
        top_row.addWidget(self._card_vacuum)

        self._card_door = _MetricCard(_ACCENT_DOOR)
        self._card_door.set_title("舱门状态")
        self._card_door.set_value("--")
        top_row.addWidget(self._card_door)

        self._card_mode = _MetricCard(_ACCENT_MODE)
        self._card_mode.set_title("运行模式")
        self._card_mode.set_value(MODE_AUTO)
        top_row.addWidget(self._card_mode)

        self._card_alarm = _MetricCard(_ACCENT_ALARM)
        self._card_alarm.set_title("活跃报警")
        self._card_alarm.set_value("0")
        top_row.addWidget(self._card_alarm)

        root.addLayout(top_row)

        # -- 中间：左侧仪表盘 + 右侧趋势图 --
        mid_row = QHBoxLayout()
        mid_row.setSpacing(12)

        # 左侧 60%：2x2 温度仪表盘
        gauge_container = QWidget()
        gauge_layout = QGridLayout(gauge_container)
        gauge_layout.setContentsMargins(0, 0, 0, 0)
        gauge_layout.setSpacing(8)

        for i in range(TEMP_CHANNELS):
            gauge = GaugeWidget()
            gauge.set_range(-50.0, 10.0)
            gauge.set_label(f"通道{i + 1}")
            gauge.set_alarm_range(DEFAULT_TEMP_LOWER_LIMIT, DEFAULT_TEMP_UPPER_LIMIT)
            self._gauges.append(gauge)
            row = i // 2
            col = i % 2
            gauge_layout.addWidget(gauge, row, col)

        mid_row.addWidget(gauge_container, stretch=6)

        # 右侧 40%：温度趋势曲线
        chart_container = QWidget()
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(0, 0, 0, 0)

        self._chart = ChartWidget()
        chart_layout.addWidget(self._chart)

        mid_row.addWidget(chart_container, stretch=4)

        root.addLayout(mid_row, stretch=1)

        # -- 底部：设备状态卡片 --
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(12)

        for device_name in [DEVICE_PUMP_INFLATE, DEVICE_PUMP_VACUUM, DEVICE_COMPRESSOR]:
            card = StatusCard()
            card.set_device_name(device_name)
            self._device_cards[device_name] = card
            bottom_row.addWidget(card)

        root.addLayout(bottom_row)

    def on_temperature_updated(self, channel: int, temp: float, timestamp: str):
        if 0 <= channel < TEMP_CHANNELS:
            self._channel_temps[channel] = temp
            self._gauges[channel].set_value(temp)

            try:
                dt = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
            except (ValueError, TypeError):
                dt = datetime.now()
            self._chart.add_point(channel, temp, dt)

        # 刷新平均温度
        if self._channel_temps:
            avg = sum(self._channel_temps.values()) / len(self._channel_temps)
            color = "#ef4444" if avg > DEFAULT_TEMP_UPPER_LIMIT or avg < DEFAULT_TEMP_LOWER_LIMIT else "#00b4d8"
            self._card_avg_temp.set_value(f"{avg:.1f} \u2103", color)

    def on_vacuum_updated(self, vacuum: float, timestamp: str):
        color = "#ef4444" if vacuum > 100.0 else "#a78bfa"
        self._card_vacuum.set_value(f"{vacuum:.1f} Pa", color)

    def on_door_status_updated(self, is_open: bool):
        if is_open:
            self._card_door.set_value("开", "#ef4444")
        else:
            self._card_door.set_value("关", "#22c55e")

    def on_device_status_changed(self, device_name: str, is_running: bool):
        if device_name not in self._device_cards:
            return

        self._device_cards[device_name].set_running(is_running)

        if is_running:
            self._device_start_times[device_name] = datetime.now()
        else:
            self._device_start_times[device_name] = None
            self._device_cards[device_name].set_duration(0)

    def on_alarm_triggered(self, alarm_record):
        self._alarm_count += 1
        color = "#ef4444" if self._alarm_count > 0 else "#f1f5f9"
        self._card_alarm.set_value(str(self._alarm_count), color)

    def update_device_durations(self):
        now = datetime.now()
        for name, start_time in self._device_start_times.items():
            if start_time is not None:
                elapsed = int((now - start_time).total_seconds())
                self._device_cards[name].set_duration(elapsed)
