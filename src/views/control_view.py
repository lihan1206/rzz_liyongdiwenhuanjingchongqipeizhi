from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QDoubleSpinBox, QFrame, QMessageBox, QSizePolicy,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont

from src.services.control_service import ControlService
from src.database.db_manager import DatabaseManager
from src.config import (
    DEVICE_PUMP_INFLATE, DEVICE_PUMP_VACUUM, DEVICE_COMPRESSOR,
    MODE_AUTO, MODE_MANUAL,
    DEFAULT_TARGET_TEMP, DEFAULT_TEMP_UPPER_LIMIT, DEFAULT_TEMP_LOWER_LIMIT,
    DEFAULT_VACUUM_TARGET, DEFAULT_VACUUM_ALARM,
)

# 设备定义：名称 -> 常量键
_DEVICES = [
    (DEVICE_PUMP_INFLATE, "充气泵"),
    (DEVICE_PUMP_VACUUM, "真空泵"),
    (DEVICE_COMPRESSOR, "冷源压缩机"),
]

_GLOBAL_STYLE = """
    QWidget {
        color: #e2e8f0;
        font-family: 'Microsoft YaHei';
    }
    QGroupBox {
        color: #94a3b8;
        font: bold 13px 'Microsoft YaHei';
        border: 1px solid #334155;
        border-radius: 6px;
        margin-top: 12px;
        padding: 16px 12px 12px 12px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 14px;
        padding: 0 6px;
    }
    QDoubleSpinBox {
        background-color: #0f172a;
        border: 1px solid #334155;
        border-radius: 4px;
        color: #e2e8f0;
        padding: 4px 8px;
        font: 13px 'Microsoft YaHei';
        min-height: 28px;
    }
    QDoubleSpinBox:focus {
        border-color: #3b82f6;
    }
    QPushButton {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 4px;
        color: #e2e8f0;
        padding: 6px 16px;
        font: 13px 'Microsoft YaHei';
        min-height: 28px;
    }
    QPushButton:hover {
        background-color: #334155;
        border-color: #475569;
    }
    QPushButton:pressed {
        background-color: #0f172a;
    }
    QPushButton:disabled {
        background-color: #111827;
        color: #4b5563;
        border-color: #1f2937;
    }
"""

_MODE_BTN_ACTIVE = """
    QPushButton {
        background-color: #1d4ed8;
        border: 1px solid #2563eb;
        border-radius: 4px;
        color: #ffffff;
        padding: 6px 16px;
        font: bold 13px 'Microsoft YaHei';
        min-height: 28px;
    }
"""

_DEVICE_CARD_STYLE = """
    QFrame {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 8px;
    }
    QFrame:hover {
        border-color: #475569;
    }
"""

_BTN_START = """
    QPushButton {
        background-color: #166534;
        border: 1px solid #22c55e;
        border-radius: 4px;
        color: #bbf7d0;
        padding: 6px 16px;
        font: bold 13px 'Microsoft YaHei';
        min-height: 28px;
    }
    QPushButton:hover { background-color: #15803d; }
    QPushButton:pressed { background-color: #14532d; }
    QPushButton:disabled {
        background-color: #111827;
        color: #4b5563;
        border-color: #1f2937;
    }
"""

_BTN_STOP = """
    QPushButton {
        background-color: #991b1b;
        border: 1px solid #ef4444;
        border-radius: 4px;
        color: #fecaca;
        padding: 6px 16px;
        font: bold 13px 'Microsoft YaHei';
        min-height: 28px;
    }
    QPushButton:hover { background-color: #b91c1c; }
    QPushButton:pressed { background-color: #7f1d1d; }
    QPushButton:disabled {
        background-color: #111827;
        color: #4b5563;
        border-color: #1f2937;
    }
"""

_BTN_APPLY = """
    QPushButton {
        background-color: #1e40af;
        border: 1px solid #3b82f6;
        border-radius: 4px;
        color: #bfdbfe;
        padding: 6px 20px;
        font: bold 13px 'Microsoft YaHei';
        min-height: 28px;
    }
    QPushButton:hover { background-color: #1d4ed8; }
    QPushButton:pressed { background-color: #1e3a8a; }
"""


class DeviceControlCard(QFrame):
    """单个设备控制卡片"""

    operate_clicked = pyqtSignal(str, bool)  # 设备名, 启动/停止

    def __init__(self, device_key: str, device_label: str, parent=None):
        super().__init__(parent)
        self._device_key = device_key
        self._device_label = device_label
        self._is_running = False
        self._duration_seconds = 0
        self._manual_enabled = False
        self.setStyleSheet(_DEVICE_CARD_STYLE)
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # 状态指示灯
        self._indicator = QLabel()
        self._indicator.setFixedSize(14, 14)
        self._set_indicator_style(False)
        layout.addWidget(self._indicator, alignment=Qt.AlignmentFlag.AlignVCenter)

        # 中间信息
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        name_label = QLabel(self._device_label)
        name_label.setStyleSheet("color: #e2e8f0; font: bold 14px 'Microsoft YaHei';")
        info_layout.addWidget(name_label)

        self._status_label = QLabel("停止")
        self._status_label.setStyleSheet("color: #94a3b8; font: 12px 'Microsoft YaHei';")
        info_layout.addWidget(self._status_label)

        self._duration_label = QLabel("00:00:00")
        self._duration_label.setStyleSheet("color: #64748b; font: 11px 'Microsoft YaHei';")
        info_layout.addWidget(self._duration_label)

        layout.addLayout(info_layout, stretch=1)

        # 启动/停止按钮
        self._btn_start = QPushButton("启动")
        self._btn_start.setStyleSheet(_BTN_START)
        self._btn_start.setFixedWidth(80)
        self._btn_start.clicked.connect(lambda: self.operate_clicked.emit(self._device_key, True))

        self._btn_stop = QPushButton("停止")
        self._btn_stop.setStyleSheet(_BTN_STOP)
        self._btn_stop.setFixedWidth(80)
        self._btn_stop.clicked.connect(lambda: self.operate_clicked.emit(self._device_key, False))
        self._btn_stop.setEnabled(False)

        layout.addWidget(self._btn_start)
        layout.addWidget(self._btn_stop)

    def _set_indicator_style(self, running: bool):
        if running:
            self._indicator.setStyleSheet("""
                QLabel {
                    background-color: #22c55e;
                    border: 2px solid #16a34a;
                    border-radius: 7px;
                }
            """)
        else:
            self._indicator.setStyleSheet("""
                QLabel {
                    background-color: #6b7280;
                    border: 2px solid #4b5563;
                    border-radius: 7px;
                }
            """)

    def set_running(self, running: bool):
        self._is_running = running
        self._set_indicator_style(running)
        if running:
            self._status_label.setText("运行中")
            self._status_label.setStyleSheet("color: #22c55e; font: 12px 'Microsoft YaHei';")
            self._btn_start.setEnabled(False)
            self._btn_stop.setEnabled(self._manual_enabled)
        else:
            self._status_label.setText("停止")
            self._status_label.setStyleSheet("color: #94a3b8; font: 12px 'Microsoft YaHei';")
            self._btn_start.setEnabled(self._manual_enabled)
            self._btn_stop.setEnabled(False)

    def set_duration(self, seconds: int):
        self._duration_seconds = seconds
        hours, remainder = divmod(seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        self._duration_label.setText(f"{hours:02d}:{minutes:02d}:{secs:02d}")

    def set_manual_enabled(self, enabled: bool):
        self._manual_enabled = enabled
        if self._is_running:
            self._btn_start.setEnabled(False)
            self._btn_stop.setEnabled(enabled)
        else:
            self._btn_start.setEnabled(enabled)
            self._btn_stop.setEnabled(False)


class ControlView(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._control_service: ControlService | None = None
        self._db = DatabaseManager.instance()
        self._device_cards: dict[str, DeviceControlCard] = {}
        # 每个设备记录启动时刻，用于计算运行时长
        self._device_start_times: dict[str, datetime | None] = {}
        for key, _ in _DEVICES:
            self._device_start_times[key] = None

        self._duration_timer = QTimer(self)
        self._duration_timer.setInterval(1000)
        self._duration_timer.timeout.connect(self._update_durations)

        self._setup_ui()
        self._connect_signals()
        self._duration_timer.start()

    def set_control_service(self, service: ControlService):
        self._control_service = service
        # 同步当前状态
        self._on_mode_changed(service.get_mode())
        for name, running in service.get_device_status().items():
            self._on_device_status_changed(name, running)
        # 连接信号
        service.mode_changed.connect(self._on_mode_changed)
        service.device_status_changed.connect(self._on_device_status_changed)

    def _setup_ui(self):
        self.setStyleSheet(_GLOBAL_STYLE)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 20, 24, 20)
        main_layout.setSpacing(16)

        main_layout.addWidget(self._build_mode_section())
        main_layout.addLayout(self._build_middle_section(), stretch=1)
        main_layout.addWidget(self._build_strategy_section())

    # ---- 顶部：运行模式切换 ----

    def _build_mode_section(self) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
            }
        """)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(16)

        label = QLabel("运行模式")
        label.setStyleSheet("color: #94a3b8; font: 13px 'Microsoft YaHei';")
        layout.addWidget(label)

        self._mode_display = QLabel(MODE_AUTO)
        self._mode_display.setStyleSheet(
            "color: #3b82f6; font: bold 22px 'Microsoft YaHei';"
        )
        layout.addWidget(self._mode_display)

        layout.addStretch()

        self._btn_auto = QPushButton("自动")
        self._btn_auto.setStyleSheet(_MODE_BTN_ACTIVE)
        self._btn_auto.setFixedWidth(90)
        self._btn_auto.setCheckable(True)
        self._btn_auto.setChecked(True)

        self._btn_manual = QPushButton("手动")
        self._btn_manual.setStyleSheet(_GLOBAL_STYLE)
        self._btn_manual.setFixedWidth(90)
        self._btn_manual.setCheckable(True)

        layout.addWidget(self._btn_auto)
        layout.addWidget(self._btn_manual)

        return frame

    # ---- 中间：左右分栏 ----

    def _build_middle_section(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(16)
        layout.addWidget(self._build_device_panel(), stretch=1)
        layout.addWidget(self._build_param_panel(), stretch=1)
        return layout

    def _build_device_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        title = QLabel("设备控制")
        title.setStyleSheet("color: #94a3b8; font: bold 14px 'Microsoft YaHei';")
        layout.addWidget(title)

        for device_key, device_label in _DEVICES:
            card = DeviceControlCard(device_key, device_label)
            card.operate_clicked.connect(self._on_device_operate)
            self._device_cards[device_key] = card
            layout.addWidget(card)

        layout.addStretch()
        return panel

    def _build_param_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 温度设定区
        layout.addWidget(self._build_temp_group())

        # 真空度设定区
        layout.addWidget(self._build_vacuum_group())

        # 当前生效参数
        layout.addWidget(self._build_current_params_group())

        layout.addStretch()
        return panel

    def _build_temp_group(self) -> QGroupBox:
        group = QGroupBox("温度设定")
        layout = QVBoxLayout(group)
        layout.setSpacing(10)

        # 目标温度
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("目标温度 (°C)"))
        self._spin_target_temp = QDoubleSpinBox()
        self._spin_target_temp.setRange(-50.0, 10.0)
        self._spin_target_temp.setDecimals(1)
        self._spin_target_temp.setSingleStep(0.5)
        self._spin_target_temp.setValue(DEFAULT_TARGET_TEMP)
        row1.addWidget(self._spin_target_temp)
        layout.addLayout(row1)

        # 报警上限
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("报警上限 (°C)"))
        self._spin_temp_upper = QDoubleSpinBox()
        self._spin_temp_upper.setRange(-50.0, 10.0)
        self._spin_temp_upper.setDecimals(1)
        self._spin_temp_upper.setSingleStep(0.5)
        self._spin_temp_upper.setValue(DEFAULT_TEMP_UPPER_LIMIT)
        row2.addWidget(self._spin_temp_upper)
        layout.addLayout(row2)

        # 报警下限
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("报警下限 (°C)"))
        self._spin_temp_lower = QDoubleSpinBox()
        self._spin_temp_lower.setRange(-50.0, 10.0)
        self._spin_temp_lower.setDecimals(1)
        self._spin_temp_lower.setSingleStep(0.5)
        self._spin_temp_lower.setValue(DEFAULT_TEMP_LOWER_LIMIT)
        row3.addWidget(self._spin_temp_lower)
        layout.addLayout(row3)

        # 应用按钮
        self._btn_apply_temp = QPushButton("应用温度参数")
        self._btn_apply_temp.setStyleSheet(_BTN_APPLY)
        self._btn_apply_temp.clicked.connect(self._on_apply_temp)
        layout.addWidget(self._btn_apply_temp, alignment=Qt.AlignmentFlag.AlignRight)

        return group

    def _build_vacuum_group(self) -> QGroupBox:
        group = QGroupBox("真空度设定")
        layout = QVBoxLayout(group)
        layout.setSpacing(10)

        # 目标真空度
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("目标真空度 (Pa)"))
        self._spin_vacuum_target = QDoubleSpinBox()
        self._spin_vacuum_target.setRange(0.0, 200.0)
        self._spin_vacuum_target.setDecimals(1)
        self._spin_vacuum_target.setSingleStep(1.0)
        self._spin_vacuum_target.setValue(DEFAULT_VACUUM_TARGET)
        row1.addWidget(self._spin_vacuum_target)
        layout.addLayout(row1)

        # 报警阈值
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("报警阈值 (Pa)"))
        self._spin_vacuum_alarm = QDoubleSpinBox()
        self._spin_vacuum_alarm.setRange(0.0, 200.0)
        self._spin_vacuum_alarm.setDecimals(1)
        self._spin_vacuum_alarm.setSingleStep(1.0)
        self._spin_vacuum_alarm.setValue(DEFAULT_VACUUM_ALARM)
        row2.addWidget(self._spin_vacuum_alarm)
        layout.addLayout(row2)

        # 应用按钮
        self._btn_apply_vacuum = QPushButton("应用真空度参数")
        self._btn_apply_vacuum.setStyleSheet(_BTN_APPLY)
        self._btn_apply_vacuum.clicked.connect(self._on_apply_vacuum)
        layout.addWidget(self._btn_apply_vacuum, alignment=Qt.AlignmentFlag.AlignRight)

        return group

    def _build_current_params_group(self) -> QGroupBox:
        group = QGroupBox("当前生效参数")
        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        self._lbl_cur_target_temp = QLabel(f"目标温度: {DEFAULT_TARGET_TEMP} °C")
        self._lbl_cur_temp_upper = QLabel(f"报警上限: {DEFAULT_TEMP_UPPER_LIMIT} °C")
        self._lbl_cur_temp_lower = QLabel(f"报警下限: {DEFAULT_TEMP_LOWER_LIMIT} °C")
        self._lbl_cur_vacuum_target = QLabel(f"目标真空度: {DEFAULT_VACUUM_TARGET} Pa")
        self._lbl_cur_vacuum_alarm = QLabel(f"报警阈值: {DEFAULT_VACUUM_ALARM} Pa")

        for lbl in (
            self._lbl_cur_target_temp, self._lbl_cur_temp_upper,
            self._lbl_cur_temp_lower, self._lbl_cur_vacuum_target,
            self._lbl_cur_vacuum_alarm,
        ):
            lbl.setStyleSheet("color: #cbd5e1; font: 12px 'Microsoft YaHei';")
            layout.addWidget(lbl)

        return group

    # ---- 底部：自动调节策略说明 ----

    def _build_strategy_section(self) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
            }
        """)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(20, 12, 20, 12)

        strategy_label = QLabel("调节策略")
        strategy_label.setStyleSheet("color: #94a3b8; font: 13px 'Microsoft YaHei';")
        layout.addWidget(strategy_label)

        self._strategy_display = QLabel("当前策略：保温中 - 设备待机")
        self._strategy_display.setStyleSheet(
            "color: #fbbf24; font: bold 14px 'Microsoft YaHei';"
        )
        layout.addWidget(self._strategy_display, stretch=1)

        return frame

    # ---- 信号连接 ----

    def _connect_signals(self):
        self._btn_auto.clicked.connect(lambda: self._request_mode_switch(MODE_AUTO))
        self._btn_manual.clicked.connect(lambda: self._request_mode_switch(MODE_MANUAL))

    def _request_mode_switch(self, target_mode: str):
        if self._control_service is None:
            return
        current = self._control_service.get_mode()
        if current == target_mode:
            return

        reply = QMessageBox.question(
            self,
            "模式切换确认",
            f"确定将运行模式从 {current} 切换为 {target_mode} 吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._control_service.set_mode(target_mode)

    # ---- 模式变更响应 ----

    def _on_mode_changed(self, mode: str):
        self._mode_display.setText(mode)
        if mode == MODE_AUTO:
            self._btn_auto.setStyleSheet(_MODE_BTN_ACTIVE)
            self._btn_auto.setChecked(True)
            self._btn_manual.setStyleSheet(_GLOBAL_STYLE)
            self._btn_manual.setChecked(False)
            self._mode_display.setStyleSheet("color: #3b82f6; font: bold 22px 'Microsoft YaHei';")
        else:
            self._btn_manual.setStyleSheet(_MODE_BTN_ACTIVE)
            self._btn_manual.setChecked(True)
            self._btn_auto.setStyleSheet(_GLOBAL_STYLE)
            self._btn_auto.setChecked(False)
            self._mode_display.setStyleSheet("color: #f59e0b; font: bold 22px 'Microsoft YaHei';")

        is_manual = mode == MODE_MANUAL
        for card in self._device_cards.values():
            card.set_manual_enabled(is_manual)

        self._update_strategy_display()

    # ---- 设备状态变更响应 ----

    def _on_device_status_changed(self, device_name: str, running: bool):
        card = self._device_cards.get(device_name)
        if card:
            card.set_running(running)

        if running:
            self._device_start_times[device_name] = datetime.now()
        else:
            self._device_start_times[device_name] = None
            card = self._device_cards.get(device_name)
            if card:
                card.set_duration(0)

        self._update_strategy_display()

    # ---- 设备操作 ----

    def _on_device_operate(self, device_key: str, start: bool):
        if self._control_service is None:
            return
        # 自动模式下禁止手动操作
        if self._control_service.get_mode() == MODE_AUTO:
            QMessageBox.information(self, "操作受限", "当前为自动模式，无法手动控制设备。请先切换至手动模式。")
            return
        self._control_service.control_device(device_key, start)

    # ---- 参数应用 ----

    def _on_apply_temp(self):
        if self._control_service is None:
            return
        target = self._spin_target_temp.value()
        upper = self._spin_temp_upper.value()
        lower = self._spin_temp_lower.value()

        if upper <= lower:
            QMessageBox.warning(self, "参数错误", "报警上限必须大于报警下限。")
            return

        self._control_service.set_target_temp(target)
        self._control_service.set_temp_limits(upper, lower)

        self._lbl_cur_target_temp.setText(f"目标温度: {target} °C")
        self._lbl_cur_temp_upper.setText(f"报警上限: {upper} °C")
        self._lbl_cur_temp_lower.setText(f"报警下限: {lower} °C")

    def _on_apply_vacuum(self):
        if self._control_service is None:
            return
        target = self._spin_vacuum_target.value()
        alarm = self._spin_vacuum_alarm.value()

        if alarm <= target:
            QMessageBox.warning(self, "参数错误", "报警阈值必须大于目标真空度。")
            return

        self._control_service.set_vacuum_target(target)
        self._control_service.set_vacuum_alarm(alarm)

        self._lbl_cur_vacuum_target.setText(f"目标真空度: {target} Pa")
        self._lbl_cur_vacuum_alarm.setText(f"报警阈值: {alarm} Pa")

    # ---- 运行时长更新 ----

    def _update_durations(self):
        now = datetime.now()
        for device_key, start_time in self._device_start_times.items():
            if start_time is not None:
                elapsed = int((now - start_time).total_seconds())
                card = self._device_cards.get(device_key)
                if card:
                    card.set_duration(elapsed)

    # ---- 策略显示 ----

    def _update_strategy_display(self):
        if self._control_service is None:
            return

        mode = self._control_service.get_mode()
        if mode == MODE_MANUAL:
            self._strategy_display.setText("当前策略：手动模式 - 由操作员控制设备")
            return

        status = self._control_service.get_device_status()
        compressor_on = status.get(DEVICE_COMPRESSOR, False)
        vacuum_on = status.get(DEVICE_PUMP_VACUUM, False)
        inflate_on = status.get(DEVICE_PUMP_INFLATE, False)

        if compressor_on and vacuum_on:
            strategy = "制冷中 - 冷源压缩机运行，真空泵运行"
        elif inflate_on:
            strategy = "充气降压中 - 充气泵运行"
        elif vacuum_on:
            strategy = "维持真空中 - 真空泵运行"
        elif compressor_on:
            strategy = "制冷中 - 冷源压缩机运行"
        else:
            strategy = "保温中 - 设备待机"

        self._strategy_display.setText(f"当前策略：{strategy}")
