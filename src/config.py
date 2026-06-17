import os

APP_NAME = "利用低温环境充气真空夹层蓄冷冷源保温舱控制系统"
APP_VERSION = "1.0.0"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "..", "data")
DB_PATH = os.path.join(DATA_DIR, "system.db")
ICON_DIR = os.path.join(BASE_DIR, "resources", "icons")
STYLE_DIR = os.path.join(BASE_DIR, "resources", "styles")

DEFAULT_ACQUISITION_INTERVAL = 5  # 秒
DEFAULT_TEMP_UPPER_LIMIT = -10.0
DEFAULT_TEMP_LOWER_LIMIT = -30.0
DEFAULT_TARGET_TEMP = -20.0
DEFAULT_VACUUM_TARGET = 50.0  # Pa
DEFAULT_VACUUM_ALARM = 100.0  # Pa

HISTORY_RETENTION_DAYS = 180
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCK_MINUTES = 15

TEMP_CHANNELS = 4

ROLE_ADMIN = "管理员"
ROLE_OPERATOR = "操作员"
ROLE_OBSERVER = "观察者"

ALARM_LEVEL_URGENT = "紧急"
ALARM_LEVEL_IMPORTANT = "重要"
ALARM_LEVEL_NORMAL = "一般"

ALARM_TYPE_TEMP_HIGH = "温度超上限"
ALARM_TYPE_TEMP_LOW = "温度超下限"
ALARM_TYPE_VACUUM = "真空度异常"
ALARM_TYPE_DEVICE = "设备故障"
ALARM_TYPE_DOOR = "舱门未关"
ALARM_TYPE_COMM = "通信异常"

DEVICE_PUMP_INFLATE = "充气泵"
DEVICE_PUMP_VACUUM = "真空泵"
DEVICE_COMPRESSOR = "冷源压缩机"

MODE_AUTO = "自动"
MODE_MANUAL = "手动"

os.makedirs(DATA_DIR, exist_ok=True)
