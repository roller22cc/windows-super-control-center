"""Windows Super Control Center V4 — Fluent-inspired functional desktop UI."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

try:
    from PySide6.QtCore import QTimer, Qt, QObject, QRunnable, QThreadPool, Signal
    from PySide6.QtGui import QPainter, QPen, QColor
    from PySide6.QtWidgets import (
        QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget,
        QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
        QWidget, QFileDialog, QLineEdit, QTextEdit, QTableWidget, QScrollArea, QSizePolicy,
        QTableWidgetItem, QHeaderView, QComboBox, QDateTimeEdit, QCheckBox, QListWidgetItem
    )
except ImportError as exc:
    raise SystemExit("V4 Fluent UI 需要 PySide6：python -m pip install -r requirements-ui.txt") from exc

from wsc import __version__, services

STYLE = """
QMainWindow,QWidget{background:#f5f7fb;color:#182230;font-family:'Segoe UI','Microsoft YaHei UI';font-size:10pt}
QFrame#Sidebar{background:#eef2f8;border:1px solid #e2e8f0;border-radius:14px}
QPushButton{background:#fff;border:1px solid #d9e1ec;border-radius:8px;padding:9px 13px;text-align:left}
QPushButton:hover{background:#e8f1ff;border-color:#8ab4f8}
QListWidget{background:transparent;border:0;outline:0}
QListWidget::item{padding:11px;border-radius:7px}
QListWidget::item:selected{background:#dceaff;color:#164a8a;font-weight:600}
QFrame#Card{background:#fff;border:1px solid #e5eaf1;border-radius:12px}
QLabel#PageTitle{font-size:22pt;font-weight:650}
QLabel#Metric{font-size:21pt;font-weight:650;color:#1459a6}
QLabel#Muted{color:#667085}
QLineEdit,QTextEdit,QTableWidget{background:#fff;border:1px solid #d5deea;border-radius:8px;padding:7px}
"""


DARK_STYLE = """
QMainWindow,QWidget{background:#20242b;color:#e6eaf0;font-family:'Segoe UI','Microsoft YaHei UI';font-size:10pt}
QFrame#Sidebar{background:#262c35;border:1px solid #343d49;border-radius:14px}
QPushButton{background:#2b323d;color:#e6eaf0;border:1px solid #414c5b;border-radius:8px;padding:9px 13px;text-align:left}
QPushButton:hover{background:#35465e;border-color:#6597d5}
QListWidget{background:transparent;border:0;outline:0}
QListWidget::item{padding:11px;border-radius:7px}
QListWidget::item:selected{background:#304b6d;color:#ffffff;font-weight:600}
QFrame#Card{background:#282f39;border:1px solid #3a4553;border-radius:12px}
QLabel#PageTitle{font-size:22pt;font-weight:650;color:#f3f6fa}
QLabel#Metric{font-size:21pt;font-weight:650;color:#8abaff}
QLabel#Muted{color:#a6b0be}
QLineEdit,QTextEdit,QTableWidget,QComboBox{background:#252c35;color:#e6eaf0;border:1px solid #414c5b;border-radius:8px;padding:7px}
"""

class Card(QFrame):
    def __init__(self, title: str, value: str = "读取中", detail: str = ""):
        super().__init__()
        self.setObjectName("Card")
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(5)
        label = QLabel(title); label.setObjectName("Muted")
        self.value = QLabel(value); self.value.setObjectName("Metric")
        self.value.setMinimumHeight(34)
        self.value.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.detail = QLabel(detail); self.detail.setObjectName("Muted")
        self.detail.setWordWrap(True)
        box.addWidget(label); box.addWidget(self.value); box.addWidget(self.detail)


class TrafficGraph(QWidget):
    """Small dependency-free upload/download history graph."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.samples = []
        self.legend = "蓝色：上传  ·  绿色：下载（KB/s）"

    def set_legend(self, legend):
        self.legend = legend
        self.update()

    def set_samples(self, samples):
        self.samples = list(samples[-60:])
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(12, 12, -12, -20)
        painter.setPen(QPen(QColor("#9aa7b8"), 1))
        painter.drawRoundedRect(rect, 8, 8)
        if len(self.samples) < 2:
            painter.setPen(QColor("#64748b"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "等待 GPU 历史采样…")
            return
        width, height = rect.width(), rect.height()
        for color, key in [("#2563eb", 0), ("#16a34a", 1)]:
            valid = [float(pair[key]) for pair in self.samples if pair[key] is not None]
            if len(valid) < 2:
                continue
            maximum = max(1.0, max(valid))
            points = []
            for n, pair in enumerate(self.samples):
                value = pair[key]
                if value is None:
                    points.append(None)
                    continue
                x = rect.left() + (n / max(1, len(self.samples)-1)) * width
                y = rect.bottom() - (float(value) / maximum) * (height - 12)
                points.append((int(x), int(y)))
            painter.setPen(QPen(QColor(color), 2))
            previous = None
            for point in points:
                if point is not None and previous is not None:
                    painter.drawLine(previous[0], previous[1], point[0], point[1])
                previous = point
        painter.setPen(QColor("#64748b"))
        painter.drawText(14, self.height()-4, self.legend)

class SnapshotSignals(QObject):
    result = Signal(object)
    error = Signal(str)
    finished = Signal()

class SnapshotWorker(QRunnable):
    """Collect potentially slow OS and vendor telemetry off the GUI thread."""
    def __init__(self):
        super().__init__()
        self.signals = SnapshotSignals()
        # Keep the QRunnable alive under explicit owner management until its
        # queued Qt signals have been delivered on the GUI thread.
        self.setAutoDelete(False)

    def run(self):
        try:
            hardware = services.hardware_snapshot()
            network = services.network_snapshot()
            gpu = services.gpu_snapshot()
            games = services.game_process_snapshot()
            game_metrics = services.game_process_metrics_snapshot(games.get("running_games", []))
            self.signals.result.emit({
                "hardware": hardware, "network": network, "gpu": gpu,
                "games": games, "game_metrics": game_metrics.get("processes", [])
            })
        except Exception as exc:
            self.signals.error.emit(str(exc))
        finally:
            self.signals.finished.emit()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Windows Super Control Center V4")
        self.resize(1380, 900); self.setMinimumSize(1080, 720)
        root = QWidget(); self.setCentralWidget(root)
        outer = QHBoxLayout(root); outer.setContentsMargins(16,16,16,16); outer.setSpacing(14)

        sidebar = QFrame(); sidebar.setObjectName("Sidebar"); sidebar.setFixedWidth(235)
        side = QVBoxLayout(sidebar)
        brand = QLabel("Windows Super\nControl Center")
        brand.setStyleSheet("font-size:17pt;font-weight:700;padding:8px")
        side.addWidget(brand)
        self.pages = ["系统概览","指令中心（原版）","硬件监控","系统维护","网络诊断",
                      "自动化中心","安全中心","游戏模式","配置备份","插件管理","系统信息"]
        self.nav = QListWidget(); self.nav.addItems(self.pages); self.nav.setCurrentRow(0)
        side.addWidget(self.nav,1)
        version = QLabel("V" + __version__ + " • 本地运行"); version.setObjectName("Muted")
        side.addWidget(version); outer.addWidget(sidebar)

        content = QVBoxLayout()
        self.title = QLabel("系统概览"); self.title.setObjectName("PageTitle")
        self.subtitle = QLabel("设备状态、快捷操作与诊断概览"); self.subtitle.setObjectName("Muted")
        header = QHBoxLayout()
        header.addWidget(self.title, 1); header.addWidget(self.subtitle)
        self.theme_selector = QComboBox()
        self.theme_selector.addItem("浅色主题", "light")
        self.theme_selector.addItem("深色主题", "dark")
        self.theme_selector.currentIndexChanged.connect(self.apply_theme)
        header.addWidget(self.theme_selector)
        content.addLayout(header)
        self._last_network_sample = None
        self._network_history = []
        self._resource_history = []
        self._game_store = services.GameSessionStore()
        self._gpu_store = services.GpuTelemetryStore()
        self._game_tracker = services.GameSessionTracker(self._game_store.load_active())
        self._last_game_detection = {"available": False, "running_games": []}
        self._refresh_inflight = False
        self._snapshot_pool = QThreadPool.globalInstance()
        self._active_snapshot_worker = None
        self._snapshot_workers = set()
        self.stack = QStackedWidget(); content.addWidget(self.stack,1)
        outer.addLayout(content,1)
        self._build_pages()
        self.load_game_session_history()
        self.nav.currentRowChanged.connect(self.change_page)
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh_live_data); self.timer.start(5000)
        self.scheduler_timer = QTimer(self); self.scheduler_timer.timeout.connect(self.process_scheduled_actions); self.scheduler_timer.start(15000)
        self.refresh_live_data()

    def closeEvent(self, event):
        # Stop periodic scheduling first. The snapshot worker can still be in a
        # slow WMI/vendor call; keep its QObject signal source alive until the
        # pool finishes, then disconnect queued callbacks before widgets die.
        if hasattr(self, "timer"):
            self.timer.stop()
        if hasattr(self, "scheduler_timer"):
            self.scheduler_timer.stop()
        if hasattr(self, "_snapshot_pool"):
            self._snapshot_pool.waitForDone(10000)
        for worker in tuple(getattr(self, "_snapshot_workers", ())):
            try:
                worker.signals.result.disconnect()
                worker.signals.error.disconnect()
                worker.signals.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
        getattr(self, "_snapshot_workers", set()).clear()
        self._active_snapshot_worker = None
        self._refresh_inflight = False
        super().closeEvent(event)

    def apply_theme(self, index: int = 0):
        theme = self.theme_selector.currentData() if hasattr(self, "theme_selector") else "light"
        app = QApplication.instance()
        if app:
            app.setStyleSheet(DARK_STYLE if theme == "dark" else STYLE)

    def _new_page(self, description: str = ""):
        # Keep all page content reachable on short displays and high-DPI screens.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        page = QWidget()
        page.setMinimumWidth(0)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 12, 12)
        layout.setSpacing(12)
        if description:
            note = QLabel(description); note.setObjectName("Muted"); note.setWordWrap(True)
            layout.addWidget(note)
        scroll.setWidget(page)
        self.stack.addWidget(scroll)
        return page, layout

    def _build_pages(self):
        # 0 — Dashboard
        page, layout = self._new_page("本机资源概览；数据每 2.5 秒刷新。")
        grid = QGridLayout(); self.dashboard_cards = {}
        for i, (key, title) in enumerate([
            ("cpu","CPU 使用率"),("memory","内存使用率"),
            ("disk","系统盘使用率"),("network","网络流量")
        ]):
            card = Card(title); self.dashboard_cards[key] = card
            grid.addWidget(card, i//2, i%2)
        layout.addLayout(grid)
        layout.addWidget(QLabel("系统性能历史（最近 60 次采样）"))
        self.resource_graph = TrafficGraph()
        self.resource_graph.set_legend("蓝色：CPU  ·  绿色：内存（%）")
        layout.addWidget(self.resource_graph)
        self.dashboard_info = QLabel(); self.dashboard_info.setObjectName("Muted")
        layout.addWidget(self.dashboard_info); layout.addStretch()

        # 1 — Legacy command center
        page, layout = self._new_page("原版 V3 命令库、收藏、自定义命令和完整旧版界面继续保留。")
        btn = QPushButton("启动原版命令中心")
        btn.clicked.connect(self.launch_legacy)
        layout.addWidget(btn); layout.addStretch()

        # 2 — Hardware
        page, layout = self._new_page("显示 CPU、内存、系统盘、可用 GPU 遥测和物理磁盘健康信息；无法读取时明确标记。")
        self.hardware_labels = {}
        for key, title in [("cpu","处理器"),("memory","物理内存"),("disk","系统盘"),("gpu","GPU")]:
            card = Card(title); self.hardware_labels[key] = card; layout.addWidget(card)
        self.hardware_inventory_text = QTextEdit(); self.hardware_inventory_text.setReadOnly(True); self.hardware_inventory_text.setMaximumHeight(220); layout.addWidget(self.hardware_inventory_text)
        self.gpu_table = QTableWidget(0, 8)
        self.gpu_table.setHorizontalHeaderLabels(["GPU / 厂商", "利用率 %", "显存已用 MB", "显存总量 MB", "温度 °C", "功耗 W", "核心 MHz", "显存 MHz"])
        self.gpu_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.gpu_table.setMinimumHeight(110)
        self.gpu_table.setMaximumHeight(210)
        self.gpu_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.gpu_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        layout.addWidget(QLabel("统一 GPU 遥测"))
        layout.addWidget(self.gpu_table)
        self.gpu_history_device = QComboBox()
        self.gpu_history_device.currentTextChanged.connect(self.refresh_gpu_history)
        layout.addWidget(QLabel("GPU 历史曲线（最近采样）"))
        layout.addWidget(self.gpu_history_device)
        self.gpu_history_graph = TrafficGraph()
        self.gpu_history_graph.set_legend("蓝色：GPU 温度 °C  ·  绿色：功耗 W（仅实际可用值）")
        layout.addWidget(self.gpu_history_graph)
        self.gpu_history_note = QLabel("尚无 GPU 遥测历史。")
        self.gpu_history_note.setObjectName("Muted")
        layout.addWidget(self.gpu_history_note)
        self.gpu_status_label = QLabel("GPU 遥测：等待采样…")
        self.gpu_status_label.setObjectName("Muted")
        layout.addWidget(self.gpu_status_label)
        inventory_btn = QPushButton("刷新 CPU / 主板 / BIOS / 内存条清单"); inventory_btn.clicked.connect(self.refresh_hardware_inventory); layout.addWidget(inventory_btn)
        self.disk_health_text = QTextEdit(); self.disk_health_text.setReadOnly(True); self.disk_health_text.setMaximumHeight(150); layout.addWidget(self.disk_health_text)
        layout.addStretch()

        # 3 — Maintenance
        page, layout = self._new_page("扫描常见临时目录并展示可检查项目；当前只做预览，不会删除文件。")
        self.maintenance_text = QTextEdit(); self.maintenance_text.setReadOnly(True)
        layout.addWidget(self.maintenance_text,1)
        maintenance_row = QHBoxLayout()
        scan_btn = QPushButton("扫描临时文件"); scan_btn.clicked.connect(self.scan_maintenance)
        report_btn = QPushButton("导出完整诊断报告"); report_btn.clicked.connect(self.export_report)
        maintenance_row.addWidget(scan_btn); maintenance_row.addWidget(report_btn); layout.addLayout(maintenance_row)

        # 4 — Network
        page, layout = self._new_page("查看网卡地址、实时吞吐速率、累计流量并对指定主机执行 Ping。")
        self.network_rate_label = QLabel("实时速率：等待采样…"); self.network_rate_label.setObjectName("Muted")
        layout.addWidget(self.network_rate_label)
        self.traffic_graph = TrafficGraph()
        self.traffic_graph.set_legend("蓝色：上传  ·  绿色：下载（KB/s）")
        layout.addWidget(self.traffic_graph)
        self.network_table = QTableWidget(0,2); self.network_table.setHorizontalHeaderLabels(["网络适配器","IP 地址"])
        self.network_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.network_table,1)
        row = QHBoxLayout(); self.ping_input = QLineEdit(); self.ping_input.setPlaceholderText("输入域名或 IP，例如 example.com")
        ping = QPushButton("开始 Ping"); ping.clicked.connect(self.run_ping)
        row.addWidget(self.ping_input,1); row.addWidget(ping); layout.addLayout(row)
        self.ping_output = QTextEdit(); self.ping_output.setReadOnly(True); self.ping_output.setMaximumHeight(130)
        layout.addWidget(self.ping_output)

        # 5 — Automation
        page, layout = self._new_page("固定白名单工作流编辑器：添加、保存、载入并运行系统入口动作。")
        self.workflow_steps = QListWidget()
        self.workflow_actions = QComboBox()
        for label, action_id in [("打开任务管理器","open_task_manager"),("打开设备管理器","open_device_manager"),("打开存储设置","open_storage_settings"),("打开 Windows 更新","open_windows_update")]:
            self.workflow_actions.addItem(label, action_id)
        layout.addWidget(self.workflow_actions)
        layout.addWidget(self.workflow_steps)
        workflow_row = QHBoxLayout()
        for label, handler in [("添加步骤",self.add_workflow_step),("移除选中",self.remove_workflow_step),("保存",self.save_workflow_dialog),("载入",self.load_workflow_dialog),("运行",self.run_workflow)]:
            button = QPushButton(label); button.clicked.connect(handler); workflow_row.addWidget(button)
        layout.addLayout(workflow_row)
        self.schedule_name = QLineEdit(); self.schedule_name.setPlaceholderText("计划任务名称")
        self.schedule_action = QComboBox()
        for label, action_id in [("打开任务管理器","open_task_manager"),("打开设备管理器","open_device_manager"),("打开存储设置","open_storage_settings"),("打开 Windows 更新","open_windows_update")]:
            self.schedule_action.addItem(label, action_id)
        self.schedule_time = QDateTimeEdit(); self.schedule_time.setCalendarPopup(True); self.schedule_time.setDateTime(__import__("PySide6.QtCore", fromlist=["QDateTime"]).QDateTime.currentDateTime().addSecs(3600))
        self.schedule_daily = QCheckBox("每日重复（仅应用运行期间执行）")
        schedule_row = QHBoxLayout()
        schedule_row.addWidget(self.schedule_name, 1); schedule_row.addWidget(self.schedule_action, 1)
        schedule_row.addWidget(self.schedule_time); schedule_row.addWidget(self.schedule_daily)
        add_schedule = QPushButton("添加计划"); add_schedule.clicked.connect(self.add_schedule_from_ui)
        schedule_row.addWidget(add_schedule); layout.addLayout(schedule_row)
        self.schedule_list = QListWidget(); self.schedule_list.setMaximumHeight(120); layout.addWidget(self.schedule_list)
        remove_schedule = QPushButton("删除选中计划"); remove_schedule.clicked.connect(self.remove_schedule_from_ui); layout.addWidget(remove_schedule)
        self.workflow_log_text = QTextEdit(); self.workflow_log_text.setReadOnly(True)
        self.workflow_log_text.setMaximumHeight(150)
        layout.addWidget(QLabel("最近执行记录"))
        layout.addWidget(self.workflow_log_text)
        log_row = QHBoxLayout()
        log_btn = QPushButton("刷新执行记录"); log_btn.clicked.connect(self.refresh_workflow_log)
        log_row.addWidget(log_btn); layout.addLayout(log_row)
        for action, label in [
            ("open_task_manager","打开任务管理器"),
            ("open_device_manager","打开设备管理器"),
            ("open_storage_settings","打开存储设置"),
            ("open_windows_update","打开 Windows 更新")
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked=False, action_id=action: self.run_action(action_id))
            layout.addWidget(btn)
        layout.addStretch()

        # 6 — Security
        page, layout = self._new_page("只读检查 Defender、防火墙、常见启动项，并可检查用户选择文件的 Authenticode 签名。")
        self.security_text = QTextEdit(); self.security_text.setReadOnly(True); layout.addWidget(self.security_text,1)
        security_row = QHBoxLayout()
        btn = QPushButton("刷新安全状态"); btn.clicked.connect(self.refresh_security)
        startup_btn = QPushButton("检查启动项"); startup_btn.clicked.connect(self.refresh_startup_items)
        signature_btn = QPushButton("验证文件签名…"); signature_btn.clicked.connect(self.verify_signature_dialog)
        security_row.addWidget(btn); security_row.addWidget(startup_btn); security_row.addWidget(signature_btn); layout.addLayout(security_row)

        # 7 — Game mode
        page, layout = self._new_page("游戏模式当前为监控模式，不会结束后台进程或更改电源计划。")
        self.game_cards = {}
        grid = QGridLayout()
        for i,(key,title) in enumerate([("cpu","CPU 使用率"),("memory","内存使用率"),("gpu","GPU 状态")]):
            card = Card(title); self.game_cards[key] = card; grid.addWidget(card,0,i)
        layout.addLayout(grid)
        self.game_detection_label = QLabel("游戏检测：等待扫描")
        self.game_detection_label.setObjectName("Muted")
        layout.addWidget(self.game_detection_label)
        self.game_session_status = QLabel("游戏会话：尚未检测到运行中的游戏")
        self.game_session_status.setObjectName("Muted")
        layout.addWidget(self.game_session_status)
        self.game_session_history = QListWidget()
        self.game_session_history.setMaximumHeight(150)
        layout.addWidget(QLabel("最近结束的游戏会话（本次运行期间）"))
        layout.addWidget(self.game_session_history)
        game_report_btn = QPushButton("导出游戏与性能报告")
        game_report_btn.clicked.connect(self.export_performance_report)
        layout.addWidget(game_report_btn)
        self.game_process_table = QTableWidget(0, 3)
        self.game_process_table.setHorizontalHeaderLabels(["进程", "PID", "内存 MB"])
        self.game_process_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(QLabel("内存占用较高的进程（只读）"))
        layout.addWidget(self.game_process_table, 1)
        layout.addStretch()

        # 8 — Backup
        page, layout = self._new_page("仅备份本应用设置。恢复前校验备份结构和 JSON 内容。")
        btn = QPushButton("备份应用设置…"); btn.clicked.connect(self.backup)
        restore_btn = QPushButton("从备份恢复设置…"); restore_btn.clicked.connect(self.restore_backup)
        layout.addWidget(btn); layout.addWidget(restore_btn); layout.addStretch()

        # 9 — Plugins
        page, layout = self._new_page("安装和卸载仅管理经过校验的 plugin.json 元数据。插件代码不会被导入或执行。")
        self.plugin_list = QListWidget(); layout.addWidget(self.plugin_list,1)
        self.plugin_text = QTextEdit(); self.plugin_text.setReadOnly(True); self.plugin_text.setMaximumHeight(110); layout.addWidget(self.plugin_text)
        plugin_row = QHBoxLayout()
        scan_btn = QPushButton("扫描"); scan_btn.clicked.connect(self.refresh_plugins)
        install_btn = QPushButton("安装清单…"); install_btn.clicked.connect(self.install_plugin_dialog)
        uninstall_btn = QPushButton("卸载选中"); uninstall_btn.clicked.connect(self.uninstall_plugin_selected)
        plugin_row.addWidget(scan_btn); plugin_row.addWidget(install_btn); plugin_row.addWidget(uninstall_btn)
        layout.addLayout(plugin_row)

        # 10 — System info
        page, layout = self._new_page("基础系统信息与应用运行环境。")
        self.system_text = QTextEdit(); self.system_text.setReadOnly(True); layout.addWidget(self.system_text,1)

    def change_page(self, index: int):
        if index < 0: return
        self.stack.setCurrentIndex(index); self.title.setText(self.pages[index])
        self.subtitle.setText("Windows 10/11 · 本地工具 · 默认只读")
        if index == 1: return
        if index == 3: self.refresh_maintenance()
        elif index == 2: self.refresh_hardware_details()
        elif index == 4: self.refresh_network()
        elif index == 5: self.refresh_scheduled_actions()
        elif index == 6: self.refresh_security()
        elif index == 7: self.refresh_game()
        elif index == 9: self.refresh_plugins()
        elif index == 10: self.refresh_system_info()

    def refresh_live_data(self):
        # Keep slow WMI, GPU vendor and process polling off the Qt event loop.
        if self._refresh_inflight: return
        self._refresh_inflight = True
        worker = SnapshotWorker()
        self._active_snapshot_worker = worker
        self._snapshot_workers.add(worker)
        worker.signals.result.connect(self.apply_live_snapshot)
        worker.signals.error.connect(self.handle_snapshot_error)
        worker.signals.finished.connect(lambda w=worker: self.finish_snapshot_refresh(w))
        self._snapshot_pool.start(worker)

    def handle_snapshot_error(self, message):
        if hasattr(self, "dashboard_info"):
            self.dashboard_info.setText("部分系统遥测暂时不可用：" + str(message)[:240])

    def finish_snapshot_refresh(self, worker):
        self._refresh_inflight = False
        if self._active_snapshot_worker is worker:
            self._active_snapshot_worker = None
        # Defer releasing the runnable/signals until the current queued signal
        # delivery cycle has returned to the event loop.
        QTimer.singleShot(0, lambda w=worker: self._snapshot_workers.discard(w))

    def apply_live_snapshot(self, data):
        snap = data["hardware"]
        cpu = f"{snap.cpu_percent:.0f}%" if snap.cpu_percent is not None else "不可用"
        memory = f"{snap.memory_percent:.0f}%" if snap.memory_percent is not None else "不可用"
        disk = f"{snap.disk_percent:.0f}%" if snap.disk_percent is not None else "不可用"
        mem_detail = (f"{snap.memory_used_gb:.2f} / {snap.memory_total_gb:.2f} GB"
                      if snap.memory_used_gb is not None and snap.memory_total_gb is not None else "需要 psutil")
        disk_detail = (f"{snap.disk_used_gb:.2f} / {snap.disk_total_gb:.2f} GB"
                       if snap.disk_used_gb is not None and snap.disk_total_gb is not None else "需要 psutil")
        vals = {"cpu":(cpu, f"{snap.logical_cpus or '—'} 个逻辑处理器"),
                "memory":(memory,mem_detail), "disk":(disk,disk_detail)}
        for key,(value,detail) in vals.items():
            card = self.dashboard_cards[key]; card.value.setText(value); card.detail.setText(detail)
        if snap.cpu_percent is not None and snap.memory_percent is not None:
            self._resource_history.append((float(snap.cpu_percent), float(snap.memory_percent)))
            self._resource_history = self._resource_history[-60:]
            self.resource_graph.set_samples(self._resource_history)
        network_data = data["network"]
        net = network_data.get("traffic") or {}
        sent = net.get("sent_bytes"); received = net.get("received_bytes")
        now = time.monotonic()
        send_rate = receive_rate = None
        if sent is not None and received is not None and self._last_network_sample is not None:
            old_time, old_sent, old_received = self._last_network_sample
            elapsed = max(now - old_time, 0.001)
            send_rate = max(0, sent - old_sent) / elapsed
            receive_rate = max(0, received - old_received) / elapsed
        if sent is not None and received is not None:
            self._last_network_sample = (now, sent, received)
        self.dashboard_cards["network"].value.setText("已连接" if net else "数据不可用")
        if send_rate is not None and receive_rate is not None:
            self.dashboard_cards["network"].detail.setText(
                f"↑ {send_rate/1024:.1f} KB/s · ↓ {receive_rate/1024:.1f} KB/s")
            self._network_history.append((send_rate/1024, receive_rate/1024))
            self._network_history = self._network_history[-60:]
            if hasattr(self, "traffic_graph"):
                self.traffic_graph.set_samples(self._network_history)
            if hasattr(self, "network_rate_label"):
                self.network_rate_label.setText(
                    f"实时速率：上传 {send_rate/1024:.1f} KB/s  ·  下载 {receive_rate/1024:.1f} KB/s  ·  "
                    f"累计发送 {sent:,} B / 接收 {received:,} B")
        else:
            self.dashboard_cards["network"].detail.setText("正在采集网络速率…")
            if hasattr(self, "network_rate_label"):
                self.network_rate_label.setText("实时速率：正在采集首个采样间隔…")
        self.dashboard_info.setText(f"{snap.platform}\n设备：{snap.hostname}\n{snap.note}")
        for key,(value,detail) in vals.items():
            if key in self.hardware_labels:
                self.hardware_labels[key].value.setText(value)
                self.hardware_labels[key].detail.setText(detail)
        gpu = data["gpu"]
        self.update_gpu_panel(gpu)
        self._gpu_store.record(gpu)
        self.refresh_gpu_history()
        if hasattr(self, "game_cards"):
            self.game_cards["cpu"].value.setText(cpu)
            self.game_cards["memory"].value.setText(memory)
            self.game_cards["gpu"].value.setText("已识别" if gpu.get("available") else "不可用")
            self.game_cards["gpu"].detail.setText(
                ("实时遥测" if gpu.get("telemetry") else "仅适配器信息")
                + " · " + str(gpu.get("provider", gpu.get("note", "")))
            )
        detection = data["games"]
        self._last_game_detection = detection
        game_metrics = data["game_metrics"]
        session_update = self._game_tracker.update(
            detection.get("running_games", []), snap.cpu_percent, snap.memory_percent, gpu,
            game_metrics=game_metrics
        )
        self._game_store.sync(session_update["active"], session_update["ended"])
        if hasattr(self, "game_session_status"):
            active = session_update["active"]
            self.game_session_status.setText(
                "游戏会话：" + ("、".join(item["name"] for item in active) if active else "当前无已识别游戏")
                + f" · 已完成 {session_update['completed_count']} 次"
            )
        if session_update["ended"]:
            self.load_game_session_history()


    def refresh_gpu_history(self, device_name=None):
        if not hasattr(self, "_gpu_store") or not hasattr(self, "gpu_history_graph"):
            return
        names = self._gpu_store.devices()
        if hasattr(self, "gpu_history_device"):
            current = device_name or self.gpu_history_device.currentText()
            if names != [self.gpu_history_device.itemText(i) for i in range(self.gpu_history_device.count())]:
                self.gpu_history_device.blockSignals(True)
                self.gpu_history_device.clear()
                self.gpu_history_device.addItems(names)
                index = self.gpu_history_device.findText(current)
                if index >= 0: self.gpu_history_device.setCurrentIndex(index)
                self.gpu_history_device.blockSignals(False)
            current = self.gpu_history_device.currentText()
        else:
            current = device_name or (names[0] if names else "")
        history = self._gpu_store.list_history(current, 60) if current else []
        samples = []
        for item in history:
            temperature = item.get("temperature_c")
            power = item.get("power_w")
            samples.append((float(temperature or 0), float(power or 0)))
        self.gpu_history_graph.set_samples(samples)
        available = sum(1 for item in history if item.get("temperature_c") is not None or item.get("power_w") is not None)
        self.gpu_history_note.setText("{} · {} 条含有效指标的历史采样；缺失数据不会绘制为零。".format(current or "无设备", available))
    def update_gpu_panel(self, gpu):
        devices = gpu.get("devices", []) if isinstance(gpu, dict) else []
        if hasattr(self, "gpu_table"):
            self.gpu_table.setRowCount(len(devices))
            keys = ("name", "utilization_percent", "memory_used_mb", "memory_total_mb",
                    "temperature_c", "power_w", "core_clock_mhz", "memory_clock_mhz")
            for row, device in enumerate(devices):
                for column, key in enumerate(keys):
                    value = device.get(key)
                    cell = "—" if value is None else (str(value) if column == 0 else "{:g}".format(value))
                    self.gpu_table.setItem(row, column, QTableWidgetItem(cell))
        if hasattr(self, "gpu_status_label"):
            self.gpu_status_label.setText(str(gpu.get("provider", "GPU")) + " · " + str(gpu.get("note", "")))
    def refresh_hardware_details(self):
        gpu = services.gpu_snapshot()
        self.update_gpu_panel(gpu)
        self.refresh_gpu_history()
        health = services.disk_health_snapshot()
        self.hardware_labels["gpu"].value.setText("已识别" if gpu.get("available") else "不可用")
        self.hardware_labels["gpu"].detail.setText(
            ("实时遥测" if gpu.get("telemetry") else "仅适配器信息")
            + " · " + str(gpu.get("provider", gpu.get("note", "")))
        )
        self.disk_health_text.setPlainText(
            "物理磁盘健康信息：\\n" +
            json.dumps(health.get("devices", health.get("note")), ensure_ascii=False, indent=2)
        )
        self.refresh_hardware_inventory()

    def refresh_hardware_inventory(self):
        data = services.hardware_inventory_snapshot()
        data["performance_sensors"] = services.thermal_snapshot()
        self.hardware_inventory_text.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))

    def add_workflow_step(self):
        self.workflow_steps.addItem(self.workflow_actions.currentData())

    def remove_workflow_step(self):
        row = self.workflow_steps.currentRow()
        if row >= 0:
            self.workflow_steps.takeItem(row)

    def _workflow_values(self):
        return [self.workflow_steps.item(i).text() for i in range(self.workflow_steps.count())]

    def save_workflow_dialog(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存工作流", "wsc-workflow.json", "JSON (*.json)")
        if path:
            try:
                QMessageBox.information(self, "工作流已保存", services.save_workflow(path, self._workflow_values()))
            except Exception as exc:
                QMessageBox.warning(self, "保存失败", str(exc))

    def load_workflow_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "载入工作流", "", "JSON (*.json)")
        if path:
            try:
                self.workflow_steps.clear()
                self.workflow_steps.addItems(services.load_workflow(path))
            except Exception as exc:
                QMessageBox.warning(self, "载入失败", str(exc))

    def run_workflow(self):
        try:
            steps = services.validate_workflow_steps(self._workflow_values())
        except Exception as exc:
            QMessageBox.warning(self, "工作流无效", str(exc))
            return
        answer = QMessageBox.question(self, "确认运行工作流", "即将按顺序运行白名单操作：\\n" + "\\n".join(steps) + "\\n是否继续？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        results = []
        for action_id in steps:
            try:
                results.append(services.run_workflow_step(action_id))
            except Exception as exc:
                results.append({"status": "error", "detail": str(exc)})
        try:
            services.record_workflow_run(steps, results)
            self.refresh_workflow_log()
        except Exception as exc:
            QMessageBox.warning(self, "日志写入失败", str(exc))
        QMessageBox.information(self, "执行结果", json.dumps(results, ensure_ascii=False, indent=2))

    def refresh_workflow_log(self):
        records = services.read_workflow_log(30)
        if not records:
            self.workflow_log_text.setPlainText("暂无工作流执行记录。")
            return
        lines = []
        for record in records:
            lines.append(f"{record['timestamp']}  ·  {record['status']}  ·  {', '.join(record['steps'])}")
            for result in record["results"]:
                lines.append(f"  - {result['status']}: {result['detail']}")
        self.workflow_log_text.setPlainText("\\n".join(lines))

    def refresh_scheduled_actions(self):
        self.schedule_list.clear()
        for item in services.list_scheduled_actions():
            status = "启用" if item["enabled"] else "已完成"
            repeat = "每日" if item["repeat"] else "一次"
            row = QListWidgetItem(f"{item['name']} · {item['run_at']} · {repeat} · {status}")
            row.setData(Qt.ItemDataRole.UserRole, item["id"])
            self.schedule_list.addItem(row)

    def add_schedule_from_ui(self):
        scheduled = self.schedule_time.dateTime().toPython().astimezone().isoformat()
        try:
            services.add_scheduled_action(self.schedule_name.text(),
                self.schedule_action.currentData(), scheduled,
                "daily" if self.schedule_daily.isChecked() else "once")
            self.refresh_scheduled_actions()
            QMessageBox.information(self, "计划已保存",
                "计划任务已保存。仅在 V4 应用保持运行时触发，不会安装系统后台任务。")
        except Exception as exc:
            QMessageBox.warning(self, "计划无效", str(exc))

    def remove_schedule_from_ui(self):
        item = self.schedule_list.currentItem()
        if item is None:
            return
        services.remove_scheduled_action(item.data(Qt.ItemDataRole.UserRole))
        self.refresh_scheduled_actions()

    def process_scheduled_actions(self):
        try:
            outcomes = services.run_due_scheduled_actions()
            if outcomes:
                self.refresh_scheduled_actions()
                self.refresh_workflow_log()
                self.statusBar().showMessage(f"已执行 {len(outcomes)} 个到期计划任务", 8000)
        except Exception as exc:
            self.statusBar().showMessage("计划任务检查失败：" + str(exc), 8000)

    def restore_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择设置备份", "", "ZIP (*.zip)")
        if not path:
            return
        answer = QMessageBox.question(self, "确认恢复设置", "这将覆盖当前应用 settings.json。是否继续？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            QMessageBox.information(self, "恢复完成", services.restore_settings(path))
        except Exception as exc:
            QMessageBox.warning(self, "恢复失败", str(exc))

    def refresh_maintenance(self):
        items = services.maintenance_recommendations()
        self.maintenance_text.setPlainText("\n\n".join(
            f"[{item['level'].upper()}] {item['title']}\n{item['detail']}" for item in items))

    def scan_maintenance(self):
        try:
            result = services.maintenance_scan()
            lines = [
                f"扫描到 {result['count']} 个普通文件",
                f"可检查总大小：{result['total_bytes'] / 1024 / 1024:.2f} MB",
                result["note"], "", "文件预览："
            ]
            lines.extend(
                f"{item['name']}  ·  {item['size_bytes']:,} bytes"
                for item in result["files"]
            )
            self.maintenance_text.setPlainText("\\n".join(lines))
        except Exception as exc:
            QMessageBox.warning(self, "扫描失败", str(exc))

    def refresh_network(self):
        data = services.network_snapshot()
        rows = data.get("addresses", [])
        self.network_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            self.network_table.setItem(row,0,QTableWidgetItem(item.get("adapter","")))
            self.network_table.setItem(row,1,QTableWidgetItem(item.get("address","")))

    def run_ping(self):
        host = self.ping_input.text().strip()
        try:
            result = services.ping_host(host)
            self.ping_output.setPlainText(result.get("output","无返回数据"))
        except Exception as exc:
            QMessageBox.warning(self,"Ping 输入无效",str(exc))

    def run_action(self, action_id: str):
        try:
            result = services.run_workflow_step(action_id)
            QMessageBox.information(self,"自动化中心",result.get("detail",result["status"]))
        except Exception as exc:
            QMessageBox.warning(self,"操作未完成",str(exc))

    def refresh_security(self):
        data = services.security_snapshot()
        self.security_text.setPlainText(json.dumps(data,ensure_ascii=False,indent=2))

    def refresh_startup_items(self):
        data = services.startup_items_snapshot()
        lines = [data.get("note", "")]
        lines.extend(f"[{item['scope']}] {item['name']}\\n{item['command']}" for item in data.get("items", []))
        self.security_text.setPlainText("\\n\\n".join(lines) if len(lines) > 1 else lines[0])

    def verify_signature_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择待验证文件", "", "可执行文件 (*.exe *.dll *.msi *.sys);;所有文件 (*.*)")
        if not path:
            return
        try:
            result = services.verify_file_signature(path)
            self.security_text.setPlainText(json.dumps(result, ensure_ascii=False, indent=2))
        except Exception as exc:
            QMessageBox.warning(self, "签名检查失败", str(exc))

    def refresh_game(self):
        data = services.game_session_snapshot()
        self.game_cards["cpu"].value.setText(
            f"{data['cpu_percent']:.0f}%" if data.get("cpu_percent") is not None else "不可用")
        self.game_cards["memory"].value.setText(
            f"{data['memory_percent']:.0f}%" if data.get("memory_percent") is not None else "不可用")
        gpu = services.gpu_snapshot()
        self.game_cards["gpu"].value.setText("已识别" if gpu.get("available") else "不可用")
        self.game_cards["gpu"].detail.setText(
            ("实时遥测" if gpu.get("telemetry") else "仅适配器信息")
            + " · " + str(gpu.get("provider", gpu.get("note", "")))
        )
        processes = services.top_process_snapshot(10)
        rows = processes.get("processes", [])
        self.game_process_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            self.game_process_table.setItem(row, 0, QTableWidgetItem(item["name"]))
            self.game_process_table.setItem(row, 1, QTableWidgetItem(str(item["pid"])))
            self.game_process_table.setItem(row, 2, QTableWidgetItem(f"{item['memory_mb']:.1f}"))
        if not processes.get("available"):
            self.game_process_table.setRowCount(1)
            self.game_process_table.setItem(0, 0, QTableWidgetItem(processes.get("note", "不可用")))
        detection = self._last_game_detection
        games = detection.get("running_games", [])
        game_metrics_data = services.game_process_metrics_snapshot(games)
        metric_rows = game_metrics_data.get("processes", [])
        self.game_process_table.setColumnCount(5)
        self.game_process_table.setHorizontalHeaderLabels(["游戏进程", "PID", "CPU %", "内存 %", "内存 MB"])
        self.game_process_table.setRowCount(len(metric_rows))
        for row, item in enumerate(metric_rows):
            self.game_process_table.setItem(row, 0, QTableWidgetItem(item["name"]))
            self.game_process_table.setItem(row, 1, QTableWidgetItem(str(item["pid"])))
            self.game_process_table.setItem(row, 2, QTableWidgetItem(f"{item['cpu_percent']:.1f}"))
            self.game_process_table.setItem(row, 3, QTableWidgetItem(f"{item['memory_percent']:.1f}"))
            self.game_process_table.setItem(row, 4, QTableWidgetItem(f"{item['memory_mb']:.1f}"))
        if not metric_rows:
            self.game_process_table.setRowCount(1)
            self.game_process_table.setItem(0, 0, QTableWidgetItem(game_metrics_data.get("note", "暂无可读取的游戏进程指标")))
        self.game_detection_label.setText(
            "正在运行：" + ("、".join(item["name"] for item in games) if games else "未识别到已知游戏")
            + " · " + detection.get("note", "")
        )

    def load_game_session_history(self):
        if not hasattr(self, "game_session_history"):
            return
        self.game_session_history.clear()
        for item in self._game_store.list_completed(20):
            label = "{} · {} · 游戏 CPU 均值 {:.1f}% · 游戏内存均值 {:.1f}%".format(
                item.get("name", "未知游戏"), item.get("started_at", ""),
                item.get("average_game_cpu_percent", 0), item.get("average_game_memory_percent", 0))
            self.game_session_history.addItem(label)

    def export_performance_report(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出性能报告", "WSC_Performance_Report.html",
            "HTML 报告 (*.html);;JSON 数据 (*.json)")
        if not path:
            return
        try:
            sessions = {
                "active": list(self._game_tracker.active.values()),
                "completed": self._game_store.list_completed(100)
            }
            saved = services.export_performance_report(
                path, self._resource_history, self._network_history, sessions)
            QMessageBox.information(self, "报告已导出", "性能报告已保存：\\n" + saved)
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", str(exc))

    def refresh_plugins(self):
        plugins = services.discover_plugins()
        self.plugin_list.clear()
        for plugin in plugins:
            row = __import__("PySide6.QtWidgets", fromlist=["QListWidgetItem"]).QListWidgetItem(
                f"{plugin['name']}  ·  {plugin['version']}  ·  {plugin['status']}")
            row.setData(Qt.ItemDataRole.UserRole, plugin["id"])
            self.plugin_list.addItem(row)
        self.plugin_text.setPlainText(
            "未发现插件清单。" if not plugins else
            f"发现 {len(plugins)} 个清单。第三方代码不会被加载或执行。")

    def install_plugin_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择插件清单", "", "JSON (*.json)")
        if not path:
            return
        try:
            result = services.install_plugin_manifest(path)
            QMessageBox.information(self, "插件清单已安装", result["name"] + "\\n" + result["status"])
            self.refresh_plugins()
        except Exception as exc:
            QMessageBox.warning(self, "安装失败", str(exc))

    def uninstall_plugin_selected(self):
        item = self.plugin_list.currentItem()
        if item is None:
            QMessageBox.information(self, "请选择插件", "请先选择要卸载的插件清单。")
            return
        plugin_id = item.data(Qt.ItemDataRole.UserRole)
        answer = QMessageBox.question(
            self, "确认卸载",
            f"仅删除插件 {plugin_id} 的清单文件，不删除插件代码。是否继续？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            services.uninstall_plugin_manifest(plugin_id)
            self.refresh_plugins()
            QMessageBox.information(self, "卸载完成", "已移除插件清单。")
        except Exception as exc:
            QMessageBox.warning(self, "卸载失败", str(exc))

    def refresh_system_info(self):
        snap = services.hardware_snapshot()
        self.system_text.setPlainText(
            f"应用版本：{__version__}\n平台：{snap.platform}\n主机名：{snap.hostname}\n"
            f"Python：{sys.version.split()[0]}\n程序路径：{Path(__file__).resolve()}\n{snap.note}")

    def export_report(self):
        path,_ = QFileDialog.getSaveFileName(self,"导出系统报告","wsc-system-report.json","JSON (*.json)")
        if path:
            try: QMessageBox.information(self,"报告已导出",services.export_system_report(path))
            except Exception as exc: QMessageBox.warning(self,"导出失败",str(exc))

    def backup(self):
        path,_ = QFileDialog.getSaveFileName(self,"备份应用设置","wsc-settings.zip","ZIP (*.zip)")
        if path:
            try: QMessageBox.information(self,"备份完成",services.backup_settings(path))
            except Exception as exc: QMessageBox.warning(self,"备份未完成",str(exc))

    def launch_legacy(self):
        import subprocess
        # In a PyInstaller build, __file__ points into the temporary bundle.
        # Launch the separately packaged legacy executable beside the V4 app.
        if getattr(sys, "frozen", False):
            legacy_exe = Path(sys.executable).resolve().parent / "legacy" / "WindowsControlCenterLegacy.exe"
            if not legacy_exe.is_file():
                QMessageBox.warning(
                    self, "未找到原版程序",
                    "未找到随 V4 一起打包的 legacy\\WindowsControlCenterLegacy.exe。请重新下载完整安装包。"
                )
                return
            command = [str(legacy_exe)]
        else:
            legacy_script = Path(__file__).resolve().parent / "windows_control_center.py"
            if not legacy_script.is_file():
                QMessageBox.warning(self, "未找到原版程序", "windows_control_center.py 不在源码目录。")
                return
            command = [sys.executable, str(legacy_script)]
        try:
            subprocess.Popen(command, cwd=str(Path(command[0]).resolve().parent), shell=False)
        except OSError as exc:
            QMessageBox.warning(self, "启动失败", str(exc))

def main():
    app = QApplication(sys.argv); app.setStyleSheet(STYLE)
    window = MainWindow(); window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
