import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont,
    QRadialGradient, QConicalGradient, QPainterPath
)


class GaugeWidget(QWidget):
    """温度仪表盘，指针式显示当前温度，支持正常/报警双色区间"""

    COLOR_BG = QColor("#1a2332")
    COLOR_NORMAL = QColor("#00b4d8")
    COLOR_ALARM = QColor("#ff6b35")
    COLOR_TICK = QColor("#4a5568")
    COLOR_TEXT = QColor("#e2e8f0")
    COLOR_NEEDLE = QColor("#f1f5f9")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._min_val = -40.0
        self._max_val = 60.0
        self._value = 0.0
        self._label = ""
        self._alarm_low = -20.0
        self._alarm_high = 40.0
        self._unit = "°C"
        self.setMinimumSize(200, 200)

    def set_range(self, min_val: float, max_val: float):
        self._min_val = min_val
        self._max_val = max_val
        self.update()

    def set_value(self, value: float):
        self._value = max(self._min_val, min(self._max_val, value))
        self.update()

    def set_label(self, text: str):
        self._label = text
        self.update()

    def set_alarm_range(self, low: float, high: float):
        self._alarm_low = low
        self._alarm_high = high
        self.update()

    def set_unit(self, unit: str):
        self._unit = unit
        self.update()

    # 起始角和跨度角（Qt角度体系：0在3点钟方向，逆时针为正）
    _START_ANGLE = 225
    _SPAN_ANGLE = -270

    def _value_to_angle(self, val: float) -> float:
        ratio = (val - self._min_val) / (self._max_val - self._min_val)
        ratio = max(0.0, min(1.0, ratio))
        return self._START_ANGLE + self._SPAN_ANGLE * ratio

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        side = min(w, h)
        painter.translate(w / 2, h / 2)
        painter.scale(side / 260.0, side / 260.0)

        self._draw_background(painter)
        self._draw_arc(painter)
        self._draw_ticks(painter)
        self._draw_needle(painter)
        self._draw_center(painter)
        self._draw_value_text(painter)
        self._draw_label(painter)

        painter.end()

    def _draw_background(self, painter: QPainter):
        grad = QRadialGradient(0, 0, 130)
        grad.setColorAt(0, QColor("#1e2d3d"))
        grad.setColorAt(1, self.COLOR_BG)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QRectF(-120, -120, 240, 240))

    def _draw_arc(self, painter: QPainter):
        pen = QPen()
        pen.setWidth(8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        r = 105
        rect = QRectF(-r, -r, 2 * r, 2 * r)

        # 低温侧报警区间（低于下限）
        pen.setColor(self.COLOR_ALARM)
        painter.setPen(pen)
        start = self._value_to_angle(self._min_val)
        span = self._value_to_angle(self._alarm_low) - start
        painter.drawArc(rect, int(start * 16), int(span * 16))

        # 正常区间（下限到上限之间）
        pen.setColor(self.COLOR_NORMAL)
        painter.setPen(pen)
        start = self._value_to_angle(self._alarm_low)
        span = self._value_to_angle(self._alarm_high) - start
        painter.drawArc(rect, int(start * 16), int(span * 16))

        # 高温侧报警区间（高于上限）
        pen.setColor(self.COLOR_ALARM)
        painter.setPen(pen)
        start = self._value_to_angle(self._alarm_high)
        span = self._value_to_angle(self._max_val) - start
        painter.drawArc(rect, int(start * 16), int(span * 16))

    def _draw_ticks(self, painter: QPainter):
        pen = QPen(self.COLOR_TICK)
        painter.setPen(pen)

        font = QFont("Microsoft YaHei", 7)
        painter.setFont(font)

        tick_count = 10
        sub_ticks = 5
        total_ticks = tick_count * sub_ticks

        for i in range(total_ticks + 1):
            ratio = i / total_ticks
            angle_deg = self._START_ANGLE + self._SPAN_ANGLE * ratio
            angle_rad = math.radians(angle_deg)

            is_major = (i % sub_ticks == 0)
            inner = 82 if is_major else 88
            outer = 95

            cos_a = math.cos(angle_rad)
            sin_a = -math.sin(angle_rad)

            x1, y1 = inner * cos_a, inner * sin_a
            x2, y2 = outer * cos_a, outer * sin_a

            pen.setWidth(2 if is_major else 1)
            painter.setPen(pen)
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

            if is_major:
                val = self._min_val + (self._max_val - self._min_val) * ratio
                text_r = 72
                tx, ty = text_r * cos_a, text_r * sin_a
                pen_tick_text = QPen(self.COLOR_TEXT)
                pen_tick_text.setWidth(1)
                painter.setPen(pen_tick_text)
                painter.drawText(
                    QRectF(tx - 18, ty - 8, 36, 16),
                    Qt.AlignmentFlag.AlignCenter,
                    f"{val:.0f}"
                )

    def _draw_needle(self, painter: QPainter):
        angle_deg = self._value_to_angle(self._value)
        angle_rad = math.radians(angle_deg)

        # 温度超出上下限即为报警
        in_alarm = self._value < self._alarm_low or self._value > self._alarm_high
        needle_color = self.COLOR_ALARM if in_alarm else self.COLOR_NORMAL

        painter.save()
        painter.rotate(-angle_deg)

        path = QPainterPath()
        path.moveTo(0, -2)
        path.lineTo(80, 0)
        path.lineTo(0, 2)
        path.closeSubpath()

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(needle_color))
        painter.drawPath(path)

        # 尾部
        tail = QPainterPath()
        tail.moveTo(0, -3)
        tail.lineTo(-18, 0)
        tail.lineTo(0, 3)
        tail.closeSubpath()
        painter.setBrush(QBrush(needle_color.darker(150)))
        painter.drawPath(tail)

        painter.restore()

    def _draw_center(self, painter: QPainter):
        grad = QRadialGradient(0, 0, 12)
        grad.setColorAt(0, QColor("#4a5568"))
        grad.setColorAt(1, QColor("#2d3748"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QRectF(-10, -10, 20, 20))

    def _draw_value_text(self, painter: QPainter):
        in_alarm = self._value < self._alarm_low or self._value > self._alarm_high
        color = self.COLOR_ALARM if in_alarm else self.COLOR_NORMAL

        font = QFont("Microsoft YaHei", 22, QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QPen(color))
        painter.drawText(
            QRectF(-70, 20, 140, 40),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._value:.1f}{self._unit}"
        )

    def _draw_label(self, painter: QPainter):
        font = QFont("Microsoft YaHei", 9)
        painter.setFont(font)
        painter.setPen(QPen(self.COLOR_TEXT))
        painter.drawText(
            QRectF(-60, 58, 120, 20),
            Qt.AlignmentFlag.AlignCenter,
            self._label
        )
