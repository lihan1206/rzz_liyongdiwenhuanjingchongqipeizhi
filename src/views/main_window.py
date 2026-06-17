from datetime import datetime

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStackedWidget, QFrame, QSizePolicy, QMessageBox,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont

from src.config import APP_NAME, ROLE_ADMIN, ROLE_OPERATOR, ROLE_OBSERVER, MODE_AUTO
from src.database.db_manager import DatabaseManager
from src.views.login_view import LoginView


class NavButton(QPushButton):
    def __init__(self, icon_char: str, text: str, parent=None):
        super().__init__(parent)
        self._icon_char = icon_char
        self._text = text
        self._selected = False
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setText(f"  {icon_char}  {text}")
        self._update_style()

    def set_selected(self, selected: bool):
        self._selected = selected
        self._update_style()

    def _update_style(self):
        if self._selected:
            self.setStyleSheet(
                "QPushButton { background-color: #0c4a6e; color: #00b4d8; border: none; "
                "border-left: 3px solid #00b4d8; border-radius: 0; text-align: left; "
                "padding-left: 16px; font-size: 13px; font-weight: bold; }"
            )
        else:
            self.setStyleSheet(
                "QPushButton { background-color: transparent; color: #94a3b8; border: none; "
                "border-left: 3px solid transparent; border-radius: 0; text-align: left; "
                "padding-left: 16px; font-size: 13px; }"
                "QPushButton:hover { background-color: #1e293b; color: #e2e8f0; }"
            )


class MainWindow(QMainWindow):
    logout_requested = pyqtSignal()

    # 导航项定义: (图标, 文字, 页面索引)
    _NAV_ITEMS = [
        ("\u25C9", "实时监控", 0),
        ("\u2699", "设备控制", 1),
        ("\u26A0", "报警管理", 2),
        ("\u25F7", "历史记录", 3),
        ("\u2630", "系统设置", 4),
        ("\u265F", "用户管理", 5),
    ]

    def __init__(self, username: str = "", role: str = "", parent=None):
        super().__init__(parent)
        self._username = username
        self._role = role
        self._current_index = 0
        self._nav_buttons: list[NavButton] = []
        self._setup_ui()
        self._start_timers()

    def _setup_ui(self):
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1280, 800)
        self.setStyleSheet("QMainWindow { background-color: #0f172a; }")

        central = QWidget()
        central.setStyleSheet("background-color: #0f172a;")
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 左侧导航栏
        nav_widget = self._build_nav_panel()
        main_layout.addWidget(nav_widget)

        # 右侧内容区
        right_widget = QWidget()
        right_widget.setStyleSheet("background-color: #0f172a;")
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # 顶部状态栏
        right_layout.addWidget(self._build_top_bar())

        # 内容区
        self._stacked = QStackedWidget()
        self._stacked.setStyleSheet("background-color: #0f172a;")

        for icon_char, text, idx in self._NAV_ITEMS:
            page = QWidget()
            page.setStyleSheet("background-color: #0f172a;")
            page_layout = QVBoxLayout(page)
            page_label = QLabel(f"{icon_char} {text}")
            page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            page_label.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
            page_label.setStyleSheet("color: #334155; background: transparent;")
            page_layout.addWidget(page_label)
            self._stacked.addWidget(page)

        right_layout.addWidget(self._stacked, 1)

        # 底部状态栏
        right_layout.addWidget(self._build_bottom_bar())

        main_layout.addWidget(right_widget, 1)

        # 默认选中第一项
        self._switch_page(0)

    def _build_nav_panel(self) -> QWidget:
        nav = QWidget()
        nav.setFixedWidth(200)
        nav.setStyleSheet("background-color: #0f172a; border-right: 1px solid #1e293b;")
        layout = QVBoxLayout(nav)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部用户信息
        user_area = QWidget()
        user_area.setStyleSheet("background-color: #0f172a; border-bottom: 1px solid #1e293b;")
        user_layout = QVBoxLayout(user_area)
        user_layout.setContentsMargins(16, 20, 16, 16)
        user_layout.setSpacing(4)

        user_label = QLabel(self._username or "未登录")
        user_label.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        user_label.setStyleSheet("color: #e2e8f0; background: transparent;")
        user_layout.addWidget(user_label)

        role_label = QLabel(self._role or "")
        role_label.setStyleSheet("color: #64748b; background: transparent; font-size: 11px;")
        user_layout.addWidget(role_label)

        layout.addWidget(user_area)

        # 导航按钮
        nav_container = QWidget()
        nav_container.setStyleSheet("background-color: transparent;")
        nav_layout = QVBoxLayout(nav_container)
        nav_layout.setContentsMargins(0, 8, 0, 0)
        nav_layout.setSpacing(2)

        for icon_char, text, idx in self._NAV_ITEMS:
            btn = NavButton(icon_char, text)
            btn.clicked.connect(lambda checked, i=idx: self._switch_page(i))
            nav_layout.addWidget(btn)
            self._nav_buttons.append(btn)

            # 用户管理仅管理员可见
            if text == "用户管理" and self._role != ROLE_ADMIN:
                btn.setVisible(False)

        nav_layout.addStretch()
        layout.addWidget(nav_container, 1)

        # 底部退出登录
        bottom_area = QWidget()
        bottom_area.setStyleSheet("background-color: transparent; border-top: 1px solid #1e293b;")
        bottom_layout = QVBoxLayout(bottom_area)
        bottom_layout.setContentsMargins(12, 12, 12, 12)

        logout_btn = QPushButton("退出登录")
        logout_btn.setFixedHeight(38)
        logout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        logout_btn.setStyleSheet(
            "QPushButton { background-color: #7f1d1d; color: #fecaca; border: 1px solid #991b1b; "
            "border-radius: 4px; font-size: 13px; }"
            "QPushButton:hover { background-color: #991b1b; }"
            "QPushButton:pressed { background-color: #7f1d1d; }"
        )
        logout_btn.clicked.connect(self._on_logout)
        bottom_layout.addWidget(logout_btn)

        layout.addWidget(bottom_area)

        return nav

    def _build_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(40)
        bar.setStyleSheet("background-color: #0f172a; border-bottom: 1px solid #1e293b;")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)

        self._time_label = QLabel("")
        self._time_label.setStyleSheet("color: #94a3b8; background: transparent; font-size: 12px;")
        layout.addWidget(self._time_label)

        layout.addStretch()

        self._mode_label = QLabel(f"运行模式: {MODE_AUTO}")
        self._mode_label.setStyleSheet("color: #00b4d8; background: transparent; font-size: 12px; font-weight: bold;")
        layout.addWidget(self._mode_label)

        layout.addSpacing(24)

        self._alarm_count_label = QLabel("报警: 0")
        self._alarm_count_label.setStyleSheet("color: #f59e0b; background: transparent; font-size: 12px; font-weight: bold;")
        layout.addWidget(self._alarm_count_label)

        return bar

    def _build_bottom_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(28)
        bar.setStyleSheet("background-color: #0f172a; border-top: 1px solid #1e293b;")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)

        self._acquisition_label = QLabel("采集状态: 停止")
        self._acquisition_label.setStyleSheet("color: #64748b; background: transparent; font-size: 11px;")
        layout.addWidget(self._acquisition_label)

        layout.addStretch()

        self._serial_label = QLabel("串口: 未连接")
        self._serial_label.setStyleSheet("color: #64748b; background: transparent; font-size: 11px;")
        layout.addWidget(self._serial_label)

        return bar

    def _switch_page(self, index: int):
        # 用户管理权限校验
        if index == 5 and self._role != ROLE_ADMIN:
            return

        self._current_index = index
        self._stacked.setCurrentIndex(index)

        for i, btn in enumerate(self._nav_buttons):
            btn.set_selected(i == index)

    def _start_timers(self):
        # 每秒刷新时间
        self._time_timer = QTimer(self)
        self._time_timer.timeout.connect(self._update_time)
        self._time_timer.start(1000)
        self._update_time()

        # 每5秒刷新报警数量
        self._alarm_timer = QTimer(self)
        self._alarm_timer.timeout.connect(self._update_alarm_count)
        self._alarm_timer.start(5000)
        self._update_alarm_count()

    def _update_time(self):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._time_label.setText(now)

    def _update_alarm_count(self):
        try:
            db = DatabaseManager.instance()
            count = db.get_unconfirmed_alarm_count()
            self._alarm_count_label.setText(f"报警: {count}")
            if count > 0:
                self._alarm_count_label.setStyleSheet(
                    "color: #ef4444; background: transparent; font-size: 12px; font-weight: bold;"
                )
            else:
                self._alarm_count_label.setStyleSheet(
                    "color: #64748b; background: transparent; font-size: 12px; font-weight: bold;"
                )
        except Exception:
            pass

    def _on_logout(self):
        reply = QMessageBox.question(
            self, "退出确认", "确定要退出登录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db = DatabaseManager.instance()
                db.insert_operation_log(self._username, "退出登录")
            except Exception:
                pass
            self.logout_requested.emit()
            self.close()

    def set_user_info(self, username: str, role: str):
        self._username = username
        self._role = role

    def update_acquisition_status(self, running: bool):
        if running:
            self._acquisition_label.setText("采集状态: 运行中")
            self._acquisition_label.setStyleSheet("color: #22c55e; background: transparent; font-size: 11px;")
        else:
            self._acquisition_label.setText("采集状态: 停止")
            self._acquisition_label.setStyleSheet("color: #64748b; background: transparent; font-size: 11px;")

    def update_serial_status(self, connected: bool):
        if connected:
            self._serial_label.setText("串口: 已连接")
            self._serial_label.setStyleSheet("color: #22c55e; background: transparent; font-size: 11px;")
        else:
            self._serial_label.setText("串口: 未连接")
            self._serial_label.setStyleSheet("color: #64748b; background: transparent; font-size: 11px;")

    def update_run_mode(self, mode: str):
        self._mode_label.setText(f"运行模式: {mode}")
