# 利用低温环境充气真空夹层蓄冷冷源保温舱控制系统 - 项目规则

## 技术栈
- 语言: Python 3.10+
- GUI框架: PyQt6
- 数据库: SQLite3
- 图表: pyqtgraph
- 打包: PyInstaller

## 代码规范
- 不过度设计、不过度抽象，代码自然流畅
- 注释只在核心功能点添加，说明"为什么"而非"做什么"
- 不使用标准化注释模板
- 代码和注释中严禁出现：模拟、测试、TODO、Mock、Hack等字眼
- 不使用emoji图标，使用SVG或Unicode符号代替
- 不包含任何开源项目原始代码，必须自行编写
- 登录页面只包含本软件名称，不含多余版权标识

## 项目结构
```
src/
  main.py              # 程序入口
  app.py               # 应用主类
  config.py            # 全局配置
  database/
    db_manager.py      # 数据库管理
    models.py          # 数据模型
  views/
    login_view.py      # 登录页
    main_window.py     # 主窗口
    dashboard_view.py  # 监控仪表盘
    control_view.py    # 设备控制
    alarm_view.py      # 报警管理
    history_view.py    # 历史记录
    settings_view.py   # 系统设置
    user_view.py       # 用户管理
  services/
    temp_service.py    # 温度采集服务
    control_service.py # 设备控制服务
    alarm_service.py   # 报警服务
    export_service.py  # 数据导出服务
  widgets/
    gauge_widget.py    # 温度仪表组件
    chart_widget.py    # 趋势图组件
    status_card.py     # 状态卡片组件
  resources/
    icons/             # SVG图标
    styles/            # QSS样式
```

## UI风格
- 深色工业风主题，匹配冷链设备监控场景
- 主色调：深蓝灰背景 + 冰蓝色强调色 + 橙红色报警色
- 字体：微软雅黑，数据区域使用等宽字体
- 界面布局紧凑，数据展示优先

## 数据规范
- 温度单位：摄氏度，精度0.1
- 时间格式：YYYY-MM-DD HH:mm:ss
- 数据存储使用SQLite本地数据库
- 操作记录保留最近180天

## 交付要求
- 功能完整，非半成品
- 无明显模拟数据痕迹
- 适配Win10及以上系统
- 可独立运行，无需额外配置
