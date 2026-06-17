import hashlib

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem,
    QDialog, QFormLayout, QLineEdit, QComboBox,
    QLabel, QMessageBox, QHeaderView, QAbstractItemView,
)
from PyQt6.QtCore import Qt

from src.database.db_manager import DatabaseManager
from src.database.models import User
from src.config import ROLE_ADMIN, ROLE_OPERATOR, ROLE_OBSERVER


_ROLE_ITEMS = [ROLE_ADMIN, ROLE_OPERATOR, ROLE_OBSERVER]


class UserView(QWidget):

    def __init__(self, db: DatabaseManager, current_username: str, parent=None):
        super().__init__(parent)
        self._db = db
        self._current_username = current_username
        self._setup_ui()
        self._refresh_table()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # 顶部操作栏
        toolbar = QHBoxLayout()
        toolbar.setSpacing(12)

        add_btn = QPushButton("添加用户")
        add_btn.clicked.connect(self._on_add_user)
        toolbar.addWidget(add_btn)

        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_table)
        toolbar.addWidget(refresh_btn)

        toolbar.addStretch()
        root.addLayout(toolbar)

        # 用户列表
        self._table = QTableWidget()
        self._table.setColumnCount(7)
        self._table.setHorizontalHeaderLabels(["序号", "用户名", "角色", "姓名", "创建时间", "状态", "操作"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(0, 50)
        self._table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Interactive)
        self._table.setColumnWidth(6, 260)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setDefaultSectionSize(42)
        root.addWidget(self._table)

    def _refresh_table(self):
        users = self._db.list_users()
        self._table.setRowCount(len(users))

        for row, user in enumerate(users):
            self._table.setItem(row, 0, QTableWidgetItem(str(user.id)))
            self._table.setItem(row, 1, QTableWidgetItem(user.username))
            self._table.setItem(row, 2, QTableWidgetItem(user.role))
            self._table.setItem(row, 3, QTableWidgetItem(user.real_name or ""))
            self._table.setItem(row, 4, QTableWidgetItem(user.created_at))

            status_text = "启用" if user.is_enabled else "禁用"
            status_item = QTableWidgetItem(status_text)
            status_item.setForeground(
                Qt.GlobalColor.green if user.is_enabled else Qt.GlobalColor.red
            )
            self._table.setItem(row, 5, status_item)

            # 操作列
            ops_widget = QWidget()
            ops_layout = QHBoxLayout(ops_widget)
            ops_layout.setContentsMargins(4, 2, 4, 2)
            ops_layout.setSpacing(6)

            edit_btn = QPushButton("编辑")
            edit_btn.setMinimumWidth(56)
            edit_btn.clicked.connect(lambda _, u=user: self._on_edit_user(u))
            ops_layout.addWidget(edit_btn)

            reset_btn = QPushButton("重置密码")
            reset_btn.setMinimumWidth(76)
            reset_btn.clicked.connect(lambda _, u=user: self._on_reset_password(u))
            ops_layout.addWidget(reset_btn)

            toggle_btn = QPushButton("禁用" if user.is_enabled else "启用")
            toggle_btn.setMinimumWidth(56)
            # 当前登录用户不可禁用自己
            if user.username == self._current_username:
                toggle_btn.setEnabled(False)
            toggle_btn.clicked.connect(lambda _, u=user: self._on_toggle_user(u))
            ops_layout.addWidget(toggle_btn)

            ops_layout.addStretch()
            self._table.setCellWidget(row, 6, ops_widget)

    def _on_add_user(self):
        dlg = UserDialog(self._db, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh_table()

    def _on_edit_user(self, user: User):
        dlg = UserDialog(self._db, user=user, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh_table()

    def _on_reset_password(self, user: User):
        dlg = ResetPasswordDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_pwd = dlg.new_password()
            user.password_hash = hashlib.sha256(new_pwd.encode("utf-8")).hexdigest()
            self._db.update_user(user)
            self._refresh_table()

    def _on_toggle_user(self, user: User):
        user.is_enabled = not user.is_enabled
        self._db.update_user(user)
        self._refresh_table()


class UserDialog(QDialog):

    def __init__(self, db: DatabaseManager, user: User = None, parent=None):
        super().__init__(parent)
        self._db = db
        self._user = user
        self._is_edit = user is not None
        self.setWindowTitle("编辑用户" if self._is_edit else "添加用户")
        self.setMinimumWidth(360)
        self._setup_ui()
        if self._is_edit:
            self._fill_data()

    def _setup_ui(self):
        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        self._username_edit = QLineEdit()
        layout.addRow("用户名:", self._username_edit)

        self._password_edit = QLineEdit()
        self._password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        if self._is_edit:
            self._password_edit.setPlaceholderText("留空则不修改")
        layout.addRow("密码:", self._password_edit)

        self._role_combo = QComboBox()
        self._role_combo.addItems(_ROLE_ITEMS)
        layout.addRow("角色:", self._role_combo)

        self._realname_edit = QLineEdit()
        layout.addRow("姓名:", self._realname_edit)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self._on_accept)
        btn_row.addWidget(ok_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        layout.addRow(btn_row)

    def _fill_data(self):
        self._username_edit.setText(self._user.username)
        self._username_edit.setReadOnly(True)
        self._username_edit.setStyleSheet("background-color: #334155; color: #94a3b8;")

        idx = _ROLE_ITEMS.index(self._user.role) if self._user.role in _ROLE_ITEMS else 0
        self._role_combo.setCurrentIndex(idx)

        self._realname_edit.setText(self._user.real_name or "")

    def _on_accept(self):
        username = self._username_edit.text().strip()
        if not username:
            QMessageBox.warning(self, "提示", "用户名不能为空")
            return

        password = self._password_edit.text()
        role = self._role_combo.currentText()
        real_name = self._realname_edit.text().strip()

        if self._is_edit:
            if password:
                self._user.password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
            self._user.role = role
            self._user.real_name = real_name
            self._db.update_user(self._user)
        else:
            if not password:
                QMessageBox.warning(self, "提示", "密码不能为空")
                return
            existing = self._db.get_user_by_username(username)
            if existing:
                QMessageBox.warning(self, "提示", "用户名已存在")
                return
            pwd_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
            new_user = User(
                username=username,
                password_hash=pwd_hash,
                role=role,
                real_name=real_name,
            )
            self._db.create_user(new_user)

        self.accept()


class ResetPasswordDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("重置密码")
        self.setMinimumWidth(320)
        self._setup_ui()

    def _setup_ui(self):
        layout = QFormLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        self._new_pwd = QLineEdit()
        self._new_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("新密码:", self._new_pwd)

        self._confirm_pwd = QLineEdit()
        self._confirm_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("确认新密码:", self._confirm_pwd)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self._on_accept)
        btn_row.addWidget(ok_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        layout.addRow(btn_row)

    def _on_accept(self):
        if not self._new_pwd.text():
            QMessageBox.warning(self, "提示", "密码不能为空")
            return
        if self._new_pwd.text() != self._confirm_pwd.text():
            QMessageBox.warning(self, "提示", "两次输入的密码不一致")
            return
        self.accept()

    def new_password(self) -> str:
        return self._new_pwd.text()
