import sys
import os

# 确保项目根目录在搜索路径中
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.app import Application

if __name__ == "__main__":
    app = Application()
    app.run()
