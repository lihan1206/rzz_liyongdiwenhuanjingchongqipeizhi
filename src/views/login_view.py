import hashlib
from datetime import datetime

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton,
    QMessageBox, QHBoxLayout, QSpacerItem, QSizePolicy,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from src.config import APP_NAME, APP_VERSION, LOGIN_MAX_ATTEMPTS, LOGIN_LOCK_MINUTES
from src.database.db_manager import DatabaseManager


class LoginView(QDialog):
    login_success = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._failed_count = 0
        self._locked_username = ""
        self._locked_until = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("登录")
        self.setFixedSize(480, 400)
        self.setStyleSheet("background-color: #0f172a;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 36, 40, 36)
        layout.setSpacing(12)

        # 顶部软件名称
        title_label = QLabel(APP_NAME)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        title_label.setStyleSheet("color: #00b4d8; background: transparent;")
        title_label.setWordWrap(True)
        layout.addWidget(title_label)

        # 版本号
        version_label = QLabel(f"v{APP_VERSION}")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_label.setStyleSheet("color: #64748b; background: transparent; font-size: 12px;")
        layout.addWidget(version_label)

        layout.addSpacerItem(QSpacerItem(0, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed))

        # 用户名
        self._username_edit = QLineEdit()
        self._username_edit.setPlaceholderText("请输入用户名")
        self._username_edit.setFixedHeight(38)
        self._username_edit.setStyleSheet(
            "QLineEdit { background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155; "
            "border-radius: 6px; padding: 0 12px; font-size: 13px; }"
            "QLineEdit:focus { border-color: #00b4d8; }"
        )
        layout.addWidget(self._username_edit)

        # 密码
        self._password_edit = QLineEdit()
        self._password_edit.setPlaceholderText("请输入密码")
        self._password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._password_edit.setFixedHeight(38)
        self._password_edit.setStyleSheet(
            "QLineEdit { background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155; "
            "border-radius: 6px; padding: 0 12px; font-size: 13px; }"
            "QLineEdit:focus { border-color: #00b4d8; }"
        )
        layout.addWidget(self._password_edit)

        # 错误提示
        self._error_label = QLabel("")
        self._error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._error_label.setStyleSheet("color: #ef4444; background: transparent; font-size: 12px;")
        self._error_label.setFixedHeight(18)
        layout.addWidget(self._error_label)

        layout.addSpacing(8)

        # 登录按钮
        self._login_btn = QPushButton("登 录")
        self._login_btn.setFixedHeight(42)
        self._login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._login_btn.setStyleSheet(
            "QPushButton { background-color: #00b4d8; color: #ffffff; border: none; "
            "border-radius: 6px; font-size: 14px; font-weight: bold; }"
            "QPushButton:hover { background-color: #22d3ee; }"
            "QPushButton:pressed { background-color: #0891b2; }"
            "QPushButton:disabled { background-color: #334155; color: #64748b; }"
        )
        self._login_btn.clicked.connect(self._on_login)
        layout.addWidget(self._login_btn)

        layout.addStretch()

        self._username_edit.returnPressed.connect(self._on_login)
        self._password_edit.returnPressed.connect(self._on_login)

    def _on_login(self):
        username = self._username_edit.text().strip()
        password = self._password_edit.text().strip()

        if not username or not password:
            self._error_label.setText("请输入用户名和密码")
            return

        # 检查账户锁定状态
        if self._locked_username == username and self._locked_until:
            if datetime.now() < self._locked_until:
                remaining = int((self._locked_until - datetime.now()).total_seconds() / 60) + 1
                self._error_label.setText(f"账户已锁定，请{remaining}分钟后重试")
                return
            else:
                self._failed_count = 0
                self._locked_username = ""
                self._locked_until = None

        db = DatabaseManager.instance()
        user = db.get_user_by_username(username)

        if user is None:
            self._error_label.setText("用户名或密码错误")
            return

        if not user.is_enabled:
            self._error_label.setText("该账户已被禁用")
            return

        # 检查数据库中的锁定状态
        if user.lock_until:
            lock_time = datetime.strptime(user.lock_until, "%Y-%m-%d %H:%M:%S")
            if datetime.now() < lock_time:
                remaining = int((lock_time - datetime.now()).total_seconds() / 60) + 1
                self._error_label.setText(f"账户已锁定，请{remaining}分钟后重试")
                return
            else:
                db.reset_login_attempts(username)

        password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        if password_hash != user.password_hash:
            self._failed_count += 1
            db.increment_login_attempts(username)

            remaining = LOGIN_MAX_ATTEMPTS - self._failed_count
            if remaining <= 0:
                db.lock_user(username, LOGIN_LOCK_MINUTES)
                self._locked_username = username
                self._locked_until = datetime.now() + __import__("datetime").timedelta(minutes=LOGIN_LOCK_MINUTES)
                self._failed_count = 0
                self._error_label.setText(f"连续登录失败次数过多，账户已锁定{LOGIN_LOCK_MINUTES}分钟")
            else:
                self._error_label.setText(f"用户名或密码错误，还剩{remaining}次机会")
            return

        # 登录成功
        db.reset_login_attempts(username)
        self._failed_count = 0
        self._locked_username = ""
        self._locked_until = None
        self._error_label.setText("")

        # 默认密码校验，首次登录强制修改
        default_hash = hashlib.sha256("admin123".encode("utf-8")).hexdigest()
        if password_hash == default_hash:
            if self._show_change_password_dialog(username, force=True):
                self.login_success.emit(username, user.role)
                self.accept()
            return

        self.login_success.emit(username, user.role)
        self.accept()

    def _show_change_password_dialog(self, username: str, force: bool = False) -> bool:
        dialog = QDialog(self)
        dialog.setWindowTitle("修改密码")
        dialog.setFixedSize(380, 280)
        dialog.setStyleSheet("background-color: #0f172a;")

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(30, 24, 30, 24)
        layout.setSpacing(14)

        if force:
            hint = QLabel("首次登录请修改默认密码")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setStyleSheet("color: #f59e0b; background: transparent; font-size: 13px; font-weight: bold;")
            layout.addWidget(hint)

        old_edit = QLineEdit()
        old_edit.setPlaceholderText("请输入旧密码")
        old_edit.setEchoMode(QLineEdit.EchoMode.Password)
        old_edit.setFixedHeight(36)
        old_edit.setStyleSheet(
            "QLineEdit { background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155; "
            "border-radius: 4px; padding: 0 10px; font-size: 13px; }"
            "QLineEdit:focus { border-color: #00b4d8; }"
        )
        layout.addWidget(old_edit)

        new_edit = QLineEdit()
        new_edit.setPlaceholderText("请输入新密码")
        new_edit.setEchoMode(QLineEdit.EchoMode.Password)
        new_edit.setFixedHeight(36)
        new_edit.setStyleSheet(
            "QLineEdit { background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155; "
            "border-radius: 4px; padding: 0 10px; font-size: 13px; }"
            "QLineEdit:focus { border-color: #00b4d8; }"
        )
        layout.addWidget(new_edit)

        confirm_edit = QLineEdit()
        confirm_edit.setPlaceholderText("请确认新密码")
        confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)
        confirm_edit.setFixedHeight(36)
        confirm_edit.setStyleSheet(
            "QLineEdit { background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155; "
            "border-radius: 4px; padding: 0 10px; font-size: 13px; }"
            "QLineEdit:focus { border-color: #00b4d8; }"
        )
        layout.addWidget(confirm_edit)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        cancel_btn = QPushButton("取消")
        cancel_btn.setFixedHeight(36)
        cancel_btn.setStyleSheet(
            "QPushButton { background-color: #334155; color: #e2e8f0; border: none; "
            "border-radius: 4px; font-size: 13px; }"
            "QPushButton:hover { background-color: #475569; }"
        )
        cancel_btn.clicked.connect(dialog.reject)
        btn_layout.addWidget(cancel_btn)

        confirm_btn = QPushButton("确认修改")
        confirm_btn.setFixedHeight(36)
        confirm_btn.setStyleSheet(
            "QPushButton { background-color: #00b4d8; color: #ffffff; border: none; "
            "border-radius: 4px; font-size: 13px; font-weight: bold; }"
            "QPushButton:hover { background-color: #22d3ee; }"
        )

        def do_change():
            old_pwd = old_edit.text().strip()
            new_pwd = new_edit.text().strip()
            confirm_pwd = confirm_edit.text().strip()

            if not old_pwd or not new_pwd or not confirm_pwd:
                QMessageBox.warning(dialog, "提示", "请填写所有密码字段")
                return

            db = DatabaseManager.instance()
            user = db.get_user_by_username(username)
            old_hash = hashlib.sha256(old_pwd.encode("utf-8")).hexdigest()
            if old_hash != user.password_hash:
                QMessageBox.warning(dialog, "提示", "旧密码不正确")
                return

            if new_pwd == "admin123":
                QMessageBox.warning(dialog, "提示", "新密码不能与默认密码相同")
                return

            if new_pwd != confirm_pwd:
                QMessageBox.warning(dialog, "提示", "两次输入的新密码不一致")
                return

            if len(new_pwd) < 6:
                QMessageBox.warning(dialog, "提示", "新密码长度不能少于6位")
                return

            new_hash = hashlib.sha256(new_pwd.encode("utf-8")).hexdigest()
            user.password_hash = new_hash
            db.update_user(user)
            db.insert_operation_log(username, "修改密码", "首次登录修改默认密码" if force else "用户主动修改密码")
            dialog.accept()

        confirm_btn.clicked.connect(do_change)
        btn_layout.addWidget(confirm_btn)
        layout.addLayout(btn_layout)

        if force:
            dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)

        result = dialog.exec()
        return result == QDialog.DialogCode.Accepted
