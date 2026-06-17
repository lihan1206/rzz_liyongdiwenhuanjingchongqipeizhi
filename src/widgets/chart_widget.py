from collections import deque
from datetime import datetime, timedelta

import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt

# 通道配色：冰蓝、青绿、琥珀、紫罗兰
_CHANNEL_COLORS = [
    (0, 180, 216),   # #00b4d8
    (34, 197, 94),   # #22c55e
    (251, 191, 36),  # #fbbf24
    (167, 139, 250), # #a78bfa
]

_CHANNEL_NAMES = ["通道1", "通道2", "通道3", "通道4"]

# 60分钟窗口
_WINDOW_SECONDS = 3600
_MAX_POINTS = 3600


class ChartWidget(QWidget):
    """多通道温度实时趋势图，自动滚动显示近60分钟数据"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._channel_data = {}
        self._channel_time = {}
        self._channel_visible = {}

        for i in range(4):
            self._channel_data[i] = deque(maxlen=_MAX_POINTS)
            self._channel_time[i] = deque(maxlen=_MAX_POINTS)
            self._channel_visible[i] = True

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        pg.setConfigOptions(
            antialias=True,
            background="#1e293b",
            foreground="#94a3b8",
        )

        self._plot_widget = pg.PlotWidget()
        self._plot_widget.setBackground("#1e293b")
        self._plot_widget.showGrid(x=True, y=True, alpha=0.15)
        self._plot_widget.setLabel("left", "温度", units="°C")
        self._plot_widget.setLabel("bottom", "时间")
        self._plot_widget.getAxis("left").setPen(pg.mkPen("#4a5568"))
        self._plot_widget.getAxis("bottom").setPen(pg.mkPen("#4a5568"))
        self._plot_widget.getAxis("left").setTextPen(pg.mkPen("#94a3b8"))
        self._plot_widget.getAxis("bottom").setTextPen(pg.mkPen("#94a3b8"))

        self._curves = []
        for i in range(4):
            color = _CHANNEL_COLORS[i]
            pen = pg.mkPen(color=color, width=2)
            curve = self._plot_widget.plot(pen=pen, name=_CHANNEL_NAMES[i])
            self._curves.append(curve)

        self._plot_widget.addLegend(offset=(10, 10), labelTextColor="#e2e8f0")
        # 重新绑定曲线到图例
        for i, curve in enumerate(self._curves):
            color = _CHANNEL_COLORS[i]
            pen = pg.mkPen(color=color, width=2)
            self._curves[i] = self._plot_widget.plot(
                pen=pen, name=_CHANNEL_NAMES[i]
            )

        layout.addWidget(self._plot_widget)

    def add_point(self, channel: int, value: float, timestamp: datetime):
        if channel not in self._channel_data:
            return

        self._channel_data[channel].append(value)
        # 转为相对于当前时间的秒偏移，便于X轴显示
        self._channel_time[channel].append(timestamp.timestamp())
        self._refresh()

    def clear(self):
        for i in range(4):
            self._channel_data[i].clear()
            self._channel_time[i].clear()
        self._refresh()

    def set_channel_visible(self, channel: int, visible: bool):
        if channel not in self._channel_visible:
            return
        self._channel_visible[channel] = visible
        self._curves[channel].setVisible(visible)
        self._refresh()

    def _refresh(self):
        now = datetime.now().timestamp()
        x_min = now - _WINDOW_SECONDS
        x_max = now

        for i in range(4):
            if not self._channel_visible[i]:
                continue
            if len(self._channel_time[i]) == 0:
                self._curves[i].setData([], [])
                continue

            times = list(self._channel_time[i])
            values = list(self._channel_data[i])
            self._curves[i].setData(x=times, y=values)

        self._plot_widget.setXRange(x_min, x_max, padding=0)

        # 自动Y轴范围
        all_vals = []
        for i in range(4):
            if self._channel_visible[i] and self._channel_data[i]:
                all_vals.extend(self._channel_data[i])
        if all_vals:
            y_min = min(all_vals) - 5
            y_max = max(all_vals) + 5
            self._plot_widget.setYRange(y_min, y_max, padding=0)
