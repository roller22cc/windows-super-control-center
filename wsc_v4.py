"""Windows Super Control Center V4 — Fluent-inspired functional desktop UI."""
from __future__ import annotations
import json, sys
from pathlib import Path

try:
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import (
        QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget,
        QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
        QWidget, QFileDialog, QLineEdit, QTextEdit, QTableWidget,
        QTableWidgetItem, QHeaderView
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

class Card(QFrame):
    def __init__(self, title: str, value: str = "读取中", detail: str = ""):
        super().__init__()
        self.setObjectName("Card")
        box = QVBoxLayout(self)
        label = QLabel(title); label.setObjectName("Muted")
        self.value = QLabel(value); self.value.setObjectName("Metric")
        self.detail = QLabel(detail); self.detail.setObjectName("Muted")
        self.detail.setWordWrap(True)
        box.addWidget(label); box.addWidget(self.value); box.addWidget(self.detail)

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
        side.addWidget(version); outer.addWidget(side)

        content = QVBoxLayout()
        self.title = QLabel("系统概览"); self.title.setObjectName("PageTitle")
        self.subtitle = QLabel("设备状态、快捷操作与诊断概览"); self.subtitle.setObjectName("Muted")
        content.addWidget(self.title); content.addWidget(self.subtitle)
        self.stack = QStackedWidget(); content.addWidget(self.stack,1)
        outer.addLayout(content,1)
        self._build_pages()
        self.nav.currentRowChanged.connect(self.change_page)
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh_live_data); self.timer.start(2500)
        self.refresh_live_data()

    def _new_page(self, description: str = ""):
        page = QWidget(); layout = QVBoxLayout(page); layout.setSpacing(12)
        if description:
            note = QLabel(description); note.setObjectName("Muted"); note.setWordWrap(True)
            layout.addWidget(note)
        self.stack.addWidget(page)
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
        self.dashboard_info = QLabel(); self.dashboard_info.setObjectName("Muted")
        layout.addWidget(self.dashboard_info); layout.addStretch()

        # 1 — Legacy command center
        page, layout = self._new_page("原版 V3 命令库、收藏、自定义命令和完整旧版界面继续保留。")
        btn = QPushButton("启动原版命令中心")
        btn.clicked.connect(self.launch_legacy)
        layout.addWidget(btn); layout.addStretch()

        # 2 — Hardware
        page, layout = self._new_page("当前显示操作系统可读取的 CPU、内存和系统盘指标。GPU 温度、CPU 温度和 SMART 健康度尚未接入，不会伪造数据。")
        self.hardware_labels = {}
        for key, title in [("cpu","处理器"),("memory","物理内存"),("disk","系统盘")]:
            card = Card(title); self.hardware_labels[key] = card; layout.addWidget(card)
        layout.addStretch()

        # 3 — Maintenance
        page, layout = self._new_page("只提供状态检查和安全建议，不会自动删除文件、修改注册表或关闭系统服务。")
        self.maintenance_text = QTextEdit(); self.maintenance_text.setReadOnly(True)
        layout.addWidget(self.maintenance_text,1)
        btn = QPushButton("导出完整诊断报告"); btn.clicked.connect(self.export_report)
        layout.addWidget(btn)

        # 4 — Network
        page, layout = self._new_page("查看网卡地址、累计流量并对指定主机执行 Ping。")
        self.network_table = QTableWidget(0,2); self.network_table.setHorizontalHeaderLabels(["网络适配器","IP 地址"])
        self.network_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.network_table,1)
        row = QHBoxLayout(); self.ping_input = QLineEdit(); self.ping_input.setPlaceholderText("输入域名或 IP，例如 example.com")
        ping = QPushButton("开始 Ping"); ping.clicked.connect(self.run_ping)
        row.addWidget(self.ping_input,1); row.addWidget(ping); layout.addLayout(row)
        self.ping_output = QTextEdit(); self.ping_output.setReadOnly(True); self.ping_output.setMaximumHeight(130)
        layout.addWidget(self.ping_output)

        # 5 — Automation
        page, layout = self._new_page("仅开放固定白名单中的系统入口；不会执行用户输入的任意命令。")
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
        page, layout = self._new_page("只读检查 Microsoft Defender 与 Windows 防火墙状态。无法读取时会明确显示原因。")
        self.security_text = QTextEdit(); self.security_text.setReadOnly(True); layout.addWidget(self.security_text,1)
        btn = QPushButton("刷新安全状态"); btn.clicked.connect(self.refresh_security)
        layout.addWidget(btn)

        # 7 — Game mode
        page, layout = self._new_page("游戏模式当前为监控模式，不会结束后台进程或更改电源计划。")
        self.game_cards = {}
        grid = QGridLayout()
        for i,(key,title) in enumerate([("cpu","CPU 使用率"),("memory","内存使用率")]):
            card = Card(title); self.game_cards[key] = card; grid.addWidget(card,0,i)
        layout.addLayout(grid); layout.addStretch()

        # 8 — Backup
        page, layout = self._new_page("当前备份范围为本应用 settings.json，不包含个人文档、注册表或 Windows 系统文件。")
        btn = QPushButton("备份应用设置…"); btn.clicked.connect(self.backup)
        layout.addWidget(btn); layout.addStretch()

        # 9 — Plugins
        page, layout = self._new_page("只读取 plugins/*/plugin.json 清单。第三方插件代码不会被导入或执行。")
        self.plugin_text = QTextEdit(); self.plugin_text.setReadOnly(True); layout.addWidget(self.plugin_text,1)
        btn = QPushButton("扫描插件清单"); btn.clicked.connect(self.refresh_plugins)
        layout.addWidget(btn)

        # 10 — System info
        page, layout = self._new_page("基础系统信息与应用运行环境。")
        self.system_text = QTextEdit(); self.system_text.setReadOnly(True); layout.addWidget(self.system_text,1)

    def change_page(self, index: int):
        if index < 0: return
        self.stack.setCurrentIndex(index); self.title.setText(self.pages[index])
        self.subtitle.setText("Windows 10/11 · 本地工具 · 默认只读")
        if index == 1: return
        if index == 3: self.refresh_maintenance()
        elif index == 4: self.refresh_network()
        elif index == 6: self.refresh_security()
        elif index == 7: self.refresh_game()
        elif index == 9: self.refresh_plugins()
        elif index == 10: self.refresh_system_info()

    def refresh_live_data(self):
        snap = services.hardware_snapshot()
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
        net = services.network_snapshot().get("traffic") or {}
        sent = net.get("sent_bytes"); received = net.get("received_bytes")
        self.dashboard_cards["network"].value.setText("已连接" if net else "数据不可用")
        self.dashboard_cards["network"].detail.setText(
            f"累计发送 {sent:,} B · 接收 {received:,} B" if sent is not None and received is not None else "网络计数暂不可用")
        self.dashboard_info.setText(f"{snap.platform}\n设备：{snap.hostname}\n{snap.note}")
        for key,(value,detail) in vals.items():
            if key in self.hardware_labels:
                self.hardware_labels[key].value.setText(value)
                self.hardware_labels[key].detail.setText(detail)
        if hasattr(self, "game_cards"):
            self.game_cards["cpu"].value.setText(cpu)
            self.game_cards["memory"].value.setText(memory)

    def refresh_maintenance(self):
        items = services.maintenance_recommendations()
        self.maintenance_text.setPlainText("\n\n".join(
            f"[{item['level'].upper()}] {item['title']}\n{item['detail']}" for item in items))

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

    def refresh_game(self):
        data = services.game_session_snapshot()
        self.game_cards["cpu"].value.setText(
            f"{data['cpu_percent']:.0f}%" if data.get("cpu_percent") is not None else "不可用")
        self.game_cards["memory"].value.setText(
            f"{data['memory_percent']:.0f}%" if data.get("memory_percent") is not None else "不可用")

    def refresh_plugins(self):
        plugins = services.discover_plugins()
        if not plugins:
            self.plugin_text.setPlainText("未发现插件清单。")
        else:
            self.plugin_text.setPlainText("\n".join(
                f"{p['name']}  {p['version']}  —  {p['status']}" for p in plugins))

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
        legacy = Path(__file__).with_name("windows_control_center.py")
        if not legacy.exists():
            QMessageBox.warning(self,"未找到原版程序","windows_control_center.py 不在当前程序目录。")
            return
        import subprocess
        try:
            subprocess.Popen([sys.executable,str(legacy)],shell=False)
        except OSError as exc:
            QMessageBox.warning(self,"启动失败",str(exc))

def main():
    app = QApplication(sys.argv); app.setStyleSheet(STYLE)
    window = MainWindow(); window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
