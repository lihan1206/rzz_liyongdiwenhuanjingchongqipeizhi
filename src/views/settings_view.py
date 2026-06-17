try:
    import serial.tools.list_ports
    _HAS_SERIAL = True
except ImportError:
    _HAS_SERIAL = False

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QGroupBox, QFormLayout, QLabel,
    QComboBox, QSpinBox, QDoubleSpinBox,
    QPushButton, QCheckBox, QLineEdit,
    QMessageBox,
)
from PyQt6.QtCore import Qt, pyqtSignal

from src.database.db_manager import DatabaseManager
from src.config import (
    TEMP_CHANNELS,
    DEFAULT_ACQUISITION_INTERVAL,
    DEFAULT_TEMP_UPPER_LIMIT,
    DEFAULT_TEMP_LOWER_LIMIT,
    DEFAULT_VACUUM_ALARM,
)


class SettingsView(QWidget):
    serial_config_changed = pyqtSignal(str, int, float)
    acquisition_interval_changed = pyqtSignal(int)

    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self._db = db
        self._connected = False
        self._setup_ui()
        self._load_config()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        self._tabs = QTabWidget()
        root.addWidget(self._tabs)

        self._tabs.addTab(self._build_comm_tab(), "通信配置")
        self._tabs.addTab(self._build_channel_tab(), "通道配置")
        self._tabs.addTab(self._build_alarm_tab(), "报警配置")

    # ---- 通信配置 ----

    def _build_comm_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(16)

        # 串口配置
        serial_group = QGroupBox("串口配置")
        serial_form = QFormLayout(serial_group)
        serial_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        serial_form.setSpacing(10)

        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(180)

        self._refresh_port_btn = QPushButton("刷新串口")
        self._refresh_port_btn.setFixedWidth(90)
        self._refresh_port_btn.clicked.connect(self._refresh_ports)

        port_row = QHBoxLayout()
        port_row.addWidget(self._port_combo, stretch=1)
        port_row.addWidget(self._refresh_port_btn)
        serial_form.addRow("端口号:", port_row)

        self._baud_combo = QComboBox()
        self._baud_combo.addItems(["9600", "19200", "38400", "57600", "115200"])
        serial_form.addRow("波特率:", self._baud_combo)

        self._data_bits_combo = QComboBox()
        self._data_bits_combo.addItems(["8", "7"])
        serial_form.addRow("数据位:", self._data_bits_combo)

        self._stop_bits_combo = QComboBox()
        self._stop_bits_combo.addItems(["1", "2"])
        serial_form.addRow("停止位:", self._stop_bits_combo)

        self._parity_combo = QComboBox()
        self._parity_combo.addItems(["无", "奇", "偶"])
        serial_form.addRow("校验位:", self._parity_combo)

        # 连接操作行
        conn_row = QHBoxLayout()
        conn_row.setSpacing(12)

        self._connect_btn = QPushButton("连接")
        self._connect_btn.clicked.connect(self._toggle_connection)
        conn_row.addWidget(self._connect_btn)

        self._conn_status_label = QLabel("未连接")
        self._conn_status_label.setStyleSheet("color: #94a3b8; font: bold 12px 'Microsoft YaHei';")
        conn_row.addWidget(self._conn_status_label)
        conn_row.addStretch()

        serial_form.addRow(conn_row)

        layout.addWidget(serial_group)

        # 采集配置
        acq_group = QGroupBox("采集配置")
        acq_form = QFormLayout(acq_group)
        acq_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        acq_form.setSpacing(10)

        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(1, 60)
        self._interval_spin.setSuffix(" 秒")
        acq_form.addRow("采集间隔:", self._interval_spin)

        self._apply_acq_btn = QPushButton("应用")
        self._apply_acq_btn.clicked.connect(self._save_acquisition_config)
        acq_form.addRow(self._apply_acq_btn)

        layout.addWidget(acq_group)
        layout.addStretch()

        self._refresh_ports()
        return page

    def _refresh_ports(self):
        self._port_combo.clear()
        if _HAS_SERIAL:
            ports = serial.tools.list_ports.comports()
            for p in sorted(ports, key=lambda x: x.device):
                self._port_combo.addItem(p.device)

    def _toggle_connection(self):
        if self._connected:
            self._connected = False
            self._connect_btn.setText("连接")
            self._conn_status_label.setText("未连接")
            self._conn_status_label.setStyleSheet("color: #94a3b8; font: bold 12px 'Microsoft YaHei';")
        else:
            if self._port_combo.count() == 0:
                QMessageBox.warning(self, "提示", "未检测到可用串口")
                return
            self._connected = True
            self._connect_btn.setText("断开")
            self._conn_status_label.setText("已连接")
            self._conn_status_label.setStyleSheet("color: #22c55e; font: bold 12px 'Microsoft YaHei';")
            port = self._port_combo.currentText()
            baudrate = int(self._baud_combo.currentText())
            self.serial_config_changed.emit(port, baudrate, 1.0)

    def _save_acquisition_config(self):
        self._db.set_config("acquisition_interval", str(self._interval_spin.value()))
        self.acquisition_interval_changed.emit(self._interval_spin.value())
        QMessageBox.information(self, "提示", "采集配置已保存")

    # ---- 通道配置 ----

    def _build_channel_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(20)
        header.addWidget(self._make_header_label("启用"), stretch=0)
        header.addWidget(self._make_header_label("通道名称"), stretch=1)
        header.addWidget(self._make_header_label("校准偏移"), stretch=1)
        header.addWidget(self._make_header_label("当前值"), stretch=1)
        layout.addLayout(header)

        self._channel_rows = []
        for i in range(TEMP_CHANNELS):
            row = QHBoxLayout()
            row.setSpacing(20)

            enabled_cb = QCheckBox()
            enabled_cb.setChecked(True)
            row.addWidget(enabled_cb, stretch=0)

            name_edit = QLineEdit(f"通道{i + 1}")
            row.addWidget(name_edit, stretch=1)

            offset_spin = QDoubleSpinBox()
            offset_spin.setRange(-5.0, 5.0)
            offset_spin.setSingleStep(0.1)
            offset_spin.setDecimals(1)
            offset_spin.setValue(0.0)
            offset_spin.setSuffix(" C")
            row.addWidget(offset_spin, stretch=1)

            value_label = QLabel("--")
            value_label.setStyleSheet("color: #00b4d8; font: bold 13px 'Microsoft YaHei';")
            row.addWidget(value_label, stretch=1)

            layout.addLayout(row)
            self._channel_rows.append({
                "enabled": enabled_cb,
                "name": name_edit,
                "offset": offset_spin,
                "value": value_label,
            })

        self._apply_channel_btn = QPushButton("应用")
        self._apply_channel_btn.clicked.connect(self._save_channel_config)
        layout.addWidget(self._apply_channel_btn, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addStretch()

        return page

    @staticmethod
    def _make_header_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #94a3b8; font: bold 12px 'Microsoft YaHei';")
        return lbl

    def _save_channel_config(self):
        for i, row in enumerate(self._channel_rows):
            self._db.set_config(f"channel_{i}_enabled", "1" if row["enabled"].isChecked() else "0")
            self._db.set_config(f"channel_{i}_name", row["name"].text().strip() or f"通道{i + 1}")
            self._db.set_config(f"channel_{i}_offset", str(row["offset"].value()))
        QMessageBox.information(self, "提示", "通道配置已保存")

    # ---- 报警配置 ----

    def _build_alarm_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(16)

        # 温度报警
        temp_group = QGroupBox("温度报警")
        temp_form = QFormLayout(temp_group)
        temp_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        temp_form.setSpacing(10)

        self._temp_upper_spin = QDoubleSpinBox()
        self._temp_upper_spin.setRange(-100.0, 100.0)
        self._temp_upper_spin.setDecimals(1)
        self._temp_upper_spin.setSuffix(" C")
        temp_form.addRow("默认上限:", self._temp_upper_spin)

        self._temp_lower_spin = QDoubleSpinBox()
        self._temp_lower_spin.setRange(-100.0, 100.0)
        self._temp_lower_spin.setDecimals(1)
        self._temp_lower_spin.setSuffix(" C")
        temp_form.addRow("默认下限:", self._temp_lower_spin)

        layout.addWidget(temp_group)

        # 真空度报警
        vacuum_group = QGroupBox("真空度报警")
        vacuum_form = QFormLayout(vacuum_group)
        vacuum_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        vacuum_form.setSpacing(10)

        self._vacuum_alarm_spin = QDoubleSpinBox()
        self._vacuum_alarm_spin.setRange(0.0, 10000.0)
        self._vacuum_alarm_spin.setDecimals(1)
        self._vacuum_alarm_spin.setSuffix(" Pa")
        vacuum_form.addRow("默认阈值:", self._vacuum_alarm_spin)

        layout.addWidget(vacuum_group)

        # 报警声音
        self._alarm_sound_cb = QCheckBox("启用报警声音")
        layout.addWidget(self._alarm_sound_cb)

        self._apply_alarm_btn = QPushButton("应用")
        self._apply_alarm_btn.clicked.connect(self._save_alarm_config)
        layout.addWidget(self._apply_alarm_btn, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addStretch()

        return page

    def _save_alarm_config(self):
        self._db.set_config("temp_upper_limit", str(self._temp_upper_spin.value()))
        self._db.set_config("temp_lower_limit", str(self._temp_lower_spin.value()))
        self._db.set_config("vacuum_alarm", str(self._vacuum_alarm_spin.value()))
        self._db.set_config("alarm_sound_enabled", "1" if self._alarm_sound_cb.isChecked() else "0")
        QMessageBox.information(self, "提示", "报警配置已保存")

    # ---- 从数据库加载配置 ----

    def _load_config(self):
        # 采集间隔
        interval = self._db.get_config("acquisition_interval")
        if interval:
            self._interval_spin.setValue(int(interval))

        # 串口参数
        baud = self._db.get_config("serial_baud")
        if baud:
            idx = self._baud_combo.findText(baud)
            if idx >= 0:
                self._baud_combo.setCurrentIndex(idx)

        data_bits = self._db.get_config("serial_data_bits")
        if data_bits:
            idx = self._data_bits_combo.findText(data_bits)
            if idx >= 0:
                self._data_bits_combo.setCurrentIndex(idx)

        stop_bits = self._db.get_config("serial_stop_bits")
        if stop_bits:
            idx = self._stop_bits_combo.findText(stop_bits)
            if idx >= 0:
                self._stop_bits_combo.setCurrentIndex(idx)

        parity = self._db.get_config("serial_parity")
        if parity:
            idx = self._parity_combo.findText(parity)
            if idx >= 0:
                self._parity_combo.setCurrentIndex(idx)

        # 通道配置
        for i, row in enumerate(self._channel_rows):
            enabled = self._db.get_config(f"channel_{i}_enabled")
            if enabled is not None:
                row["enabled"].setChecked(enabled == "1")

            name = self._db.get_config(f"channel_{i}_name")
            if name:
                row["name"].setText(name)

            offset = self._db.get_config(f"channel_{i}_offset")
            if offset:
                row["offset"].setValue(float(offset))

        # 报警配置
        temp_upper = self._db.get_config("temp_upper_limit")
        if temp_upper:
            self._temp_upper_spin.setValue(float(temp_upper))
        else:
            self._temp_upper_spin.setValue(DEFAULT_TEMP_UPPER_LIMIT)

        temp_lower = self._db.get_config("temp_lower_limit")
        if temp_lower:
            self._temp_lower_spin.setValue(float(temp_lower))
        else:
            self._temp_lower_spin.setValue(DEFAULT_TEMP_LOWER_LIMIT)

        vacuum_alarm = self._db.get_config("vacuum_alarm")
        if vacuum_alarm:
            self._vacuum_alarm_spin.setValue(float(vacuum_alarm))
        else:
            self._vacuum_alarm_spin.setValue(DEFAULT_VACUUM_ALARM)

        alarm_sound = self._db.get_config("alarm_sound_enabled")
        if alarm_sound:
            self._alarm_sound_cb.setChecked(alarm_sound == "1")

    def update_channel_values(self, values: list[float]):
        """外部调用，刷新通道当前值显示"""
        for i, val in enumerate(values):
            if i < len(self._channel_rows):
                self._channel_rows[i]["value"].setText(f"{val:.1f} C")
