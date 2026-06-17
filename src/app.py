import sys
import os

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont

from src.config import APP_NAME, STYLE_DIR


class Application:
    def __init__(self):
        self._app = QApplication(sys.argv)
        self._app.setApplicationName(APP_NAME)
        self._load_style()
        font = QFont("Microsoft YaHei", 12)
        self._app.setFont(font)

        self._main_window = None
        self._temp_service = None
        self._control_service = None
        self._alarm_service = None
        self._current_username = ""
        self._current_role = ""

    def _load_style(self):
        qss_path = os.path.join(STYLE_DIR, "dark_theme.qss")
        if os.path.exists(qss_path):
            with open(qss_path, "r", encoding="utf-8") as f:
                self._app.setStyleSheet(f.read())

    def run(self):
        from src.views.login_view import LoginView

        while True:
            login = LoginView()
            if login.exec() != LoginView.DialogCode.Accepted:
                break

            # 登录成功后获取用户信息
            self._current_username = login._username_edit.text().strip()
            from src.database.db_manager import DatabaseManager
            user = DatabaseManager.instance().get_user_by_username(self._current_username)
            if user:
                self._current_role = user.role
            else:
                break

            self._init_services()
            self._init_main_window()
            self._connect_signals()

            self._temp_service.start()
            self._main_window.update_acquisition_status(True)
            self._main_window.update_serial_status(
                self._temp_service._using_serial
            )

            self._main_window.show()
            result = self._app.exec()

            self._temp_service.stop()
            self._main_window = None

            if result != 12345:
                break

        sys.exit(0)

    def _init_services(self):
        from src.services.temp_service import TempService
        from src.services.control_service import ControlService
        from src.services.alarm_service import AlarmService

        self._temp_service = TempService()
        self._control_service = ControlService()
        self._control_service.set_username(self._current_username)
        self._alarm_service = AlarmService()

    def _init_main_window(self):
        from src.views.main_window import MainWindow
        from src.views.dashboard_view import DashboardView
        from src.views.control_view import ControlView
        from src.views.alarm_view import AlarmView
        from src.views.history_view import HistoryView
        from src.views.settings_view import SettingsView
        from src.views.user_view import UserView
        from src.database.db_manager import DatabaseManager

        db = DatabaseManager.instance()

        self._main_window = MainWindow(self._current_username, self._current_role)
        stack = self._main_window._stacked

        # 清除占位页面
        while stack.count() > 0:
            stack.removeWidget(stack.widget(0))

        # 实例化各页面
        self._dashboard = DashboardView()
        stack.addWidget(self._dashboard)

        self._control = ControlView()
        self._control.set_control_service(self._control_service)
        stack.addWidget(self._control)

        self._alarm = AlarmView()
        self._alarm.set_current_user(self._current_username)
        stack.addWidget(self._alarm)

        self._history = HistoryView()
        stack.addWidget(self._history)

        self._settings = SettingsView(db)
        stack.addWidget(self._settings)

        self._user_view = UserView(db, self._current_username)
        stack.addWidget(self._user_view)

        self._main_window._switch_page(0)

    def _connect_signals(self):
        # 温度采集 -> 仪表盘
        self._temp_service.temperature_updated.connect(
            self._dashboard.on_temperature_updated
        )
        self._temp_service.vacuum_updated.connect(
            self._dashboard.on_vacuum_updated
        )
        self._temp_service.door_status_updated.connect(
            self._dashboard.on_door_status_updated
        )

        # 温度采集 -> 控制服务
        self._temp_service.temperature_updated.connect(
            self._control_service.update_current_temps
        )
        self._temp_service.vacuum_updated.connect(
            self._control_service.update_current_vacuum
        )

        # 温度采集 -> 报警检查
        self._temp_service.temperature_updated.connect(
            self._check_alarms_on_update
        )

        # 设备状态 -> 仪表盘
        self._control_service.device_status_changed.connect(
            self._dashboard.on_device_status_changed
        )

        # 模式变更 -> 状态栏
        self._control_service.mode_changed.connect(
            self._main_window.update_run_mode
        )

        # 报警 -> 仪表盘
        self._alarm_service.alarm_triggered.connect(
            self._dashboard.on_alarm_triggered
        )

        # 采集错误 -> 状态栏
        self._temp_service.acquisition_error.connect(
            lambda msg: self._main_window.update_serial_status(False)
        )

        # 设置页信号
        self._settings.serial_config_changed.connect(
            self._on_serial_config_changed
        )
        self._settings.acquisition_interval_changed.connect(
            self._temp_service.set_interval
        )

        # 退出登录
        self._main_window.logout_requested.connect(
            self._on_logout
        )

    def _check_alarms_on_update(self, channel, temp, timestamp):
        current_temps = dict(self._control_service._current_temps)
        vacuum = self._control_service._current_vacuum
        device_statuses = self._control_service.get_device_status()
        door_open = self._temp_service._door_open
        self._alarm_service.check_alarms(
            current_temps, vacuum, device_statuses, door_open
        )

    def _on_serial_config_changed(self, port, baudrate, timeout):
        self._temp_service.set_serial_config(port, baudrate, timeout)
        self._temp_service.stop()
        self._temp_service._init_acquisition_channel()
        self._temp_service.start()
        self._main_window.update_serial_status(
            self._temp_service._using_serial
        )

    def _on_logout(self):
        # 用自定义退出码标识退出登录（非关闭窗口）
        self._app.exit(12345)
