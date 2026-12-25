"""Windows Super Control Center V2 Fluent-inspired desktop shell."""
import json, sys
try:
 from PySide6.QtCore import QTimer
 from PySide6.QtWidgets import QApplication,QFrame,QGridLayout,QHBoxLayout,QLabel,QListWidget,QMainWindow,QMessageBox,QPushButton,QStackedWidget,QVBoxLayout,QWidget,QFileDialog
except ImportError as exc:
 raise SystemExit("V2 Fluent UI 需要 PySide6：python -m pip install -r requirements-ui.txt") from exc
from wsc import __version__, services
STYLE = """QMainWindow,QWidget{background:#f5f7fb;color:#182230;font-family:Segoe UI,Microsoft YaHei UI;font-size:10pt} QFrame#Sidebar{background:#eef2f8;border:1px solid #e2e8f0;border-radius:14px} QPushButton{background:white;border:1px solid #d9e1ec;border-radius:8px;padding:9px 13px;text-align:left} QPushButton:hover{background:#e8f1ff;border-color:#8ab4f8} QListWidget{background:transparent;border:0} QListWidget::item{padding:11px;border-radius:7px} QListWidget::item:selected{background:#dceaff;color:#164a8a;font-weight:600} QFrame#Card{background:white;border:1px solid #e5eaf1;border-radius:12px} QLabel#PageTitle{font-size:22pt;font-weight:650} QLabel#Metric{font-size:21pt;font-weight:650;color:#1459a6} QLabel#Muted{color:#667085}"""
class Card(QFrame):
 def __init__(self,title):
  super().__init__(); self.setObjectName("Card"); box=QVBoxLayout(self)
  label=QLabel(title); label.setObjectName("Muted"); self.value=QLabel("读取中"); self.value.setObjectName("Metric"); self.detail=QLabel("等待本机数据"); self.detail.setObjectName("Muted")
  box.addWidget(label); box.addWidget(self.value); box.addWidget(self.detail)
class MainWindow(QMainWindow):
 def __init__(self):
  super().__init__(); self.setWindowTitle("Windows Super Control Center V2"); self.resize(1380,880); self.setMinimumSize(1080,700)
  root=QWidget(); self.setCentralWidget(root); outer=QHBoxLayout(root); outer.setContentsMargins(16,16,16,16); outer.setSpacing(14)
  sidebar=QFrame(); sidebar.setObjectName("Sidebar"); sidebar.setFixedWidth(225); side=QVBoxLayout(sidebar)
  brand=QLabel("Windows Super\\nControl Center"); brand.setStyleSheet("font-size:17pt;font-weight:700;padding:8px"); side.addWidget(brand)
  self.pages=["系统概览","指令中心（原版）","硬件监控","系统维护","网络诊断","自动化中心","安全中心","游戏模式","配置备份","插件管理","系统信息"]
  self.nav=QListWidget(); self.nav.addItems(self.pages); self.nav.setCurrentRow(0); side.addWidget(self.nav,1); side.addWidget(QLabel("V"+__version__+" • 本地运行")); outer.addWidget(side)
  content=QVBoxLayout(); self.title=QLabel("系统概览"); self.title.setObjectName("PageTitle"); self.subtitle=QLabel("设备状态、快捷入口与诊断概览"); self.subtitle.setObjectName("Muted"); content.addWidget(self.title); content.addWidget(self.subtitle)
  self.stack=QStackedWidget(); content.addWidget(self.stack,1); outer.addLayout(content,1); self._build_pages(); self.nav.currentRowChanged.connect(self.change_page)
  self.timer=QTimer(self); self.timer.timeout.connect(self.refresh_dashboard); self.timer.start(2500); self.refresh_dashboard()
 def _page(self,description=""):
  page=QWidget(); layout=QVBoxLayout(page)
  if description:
   note=QLabel(description); note.setObjectName("Muted"); note.setWordWrap(True); layout.addWidget(note)
  self.stack.addWidget(page); return page,layout
 def _build_pages(self):
  page,layout=self._page("本机实时资源快照"); grid=QGridLayout(); self.cards={}
  for i,(key,title) in enumerate([("cpu","CPU 使用率"),("memory","内存使用率"),("disk","系统盘使用率"),("network","网络状态")]):
   card=Card(title); self.cards[key]=card; grid.addWidget(card,i//2,i%2)
  layout.addLayout(grid); self.dashboard_info=QLabel(); self.dashboard_info.setObjectName("Muted"); layout.addWidget(self.dashboard_info); layout.addStretch()
  self._page("原有命令目录、收藏、自定义命令和进程查看完整保留，可通过 windows_control_center.py 使用。")
  self._page("CPU、内存和系统盘快照。GPU、温度与 SMART 数据需依硬件驱动逐步接入。")
  page,layout=self._page("仅提供诊断建议；删除文件、修复系统等写操作必须预览并二次确认。"); btn=QPushButton("导出系统诊断 JSON 报告"); btn.clicked.connect(self.export_report); layout.addWidget(btn)
  self._page("查看网卡地址与流量计数。")
  page,layout=self._page("V2 初始动作使用固定白名单，不接受任意 Shell 命令。")
  for action,label in [("open_task_manager","打开任务管理器"),("open_device_manager","打开设备管理器"),("open_storage_settings","打开存储设置"),("open_windows_update","打开 Windows 更新")]:
   button=QPushButton(label); button.clicked.connect(lambda checked=False,a=action:self.run_action(a)); layout.addWidget(button)
  self._page("仅读取 Defender 与防火墙状态，不提供关闭安全防护功能。")
  self._page("监控模式：显示资源使用情况，不会结束进程或更改电源计划。")
  page,layout=self._page("仅备份本应用设置文件，不备份个人文档、注册表或 Windows 系统文件。"); btn=QPushButton("备份应用设置…"); btn.clicked.connect(self.backup); layout.addWidget(btn)
  page,layout=self._page("插件清单仅作为数据读取；当前版本不会导入或执行第三方代码。"); self.plugin_list=QLabel("尚未发现插件"); self.plugin_list.setWordWrap(True); layout.addWidget(self.plugin_list)
  self._page("系统版本和基础设备信息。")
 def change_page(self,index):
  if index<0:return
  self.stack.setCurrentIndex(index); self.title.setText(self.pages[index]); self.subtitle.setText("Windows 10/11 · 本地工具 · 默认只读")
  if index==4: QMessageBox.information(self,"网络诊断",json.dumps(services.network_snapshot(),ensure_ascii=False,indent=2))
  elif index==6: QMessageBox.information(self,"安全状态（只读）",json.dumps(services.security_snapshot(),ensure_ascii=False,indent=2))
  elif index==9:
   plugins=services.discover_plugins(); self.plugin_list.setText("\\n".join(p["name"]+" "+p["version"]+" — "+p["status"] for p in plugins) if plugins else "未发现插件。")
  elif index==7: QMessageBox.information(self,"游戏模式（监控）",json.dumps(services.game_session_snapshot(),ensure_ascii=False,indent=2))
 def refresh_dashboard(self):
  snap=services.hardware_snapshot()
  values={"cpu":(f"{snap.cpu_percent:.0f}%" if snap.cpu_percent is not None else "未启用",str(snap.logical_cpus or "—")+" 个逻辑处理器"),"memory":(f"{snap.memory_percent:.0f}%" if snap.memory_percent is not None else "未启用",f"{snap.memory_used_gb or \"—\"} / {snap.memory_total_gb or \"—\"} GB"),"disk":(f"{snap.disk_percent:.0f}%" if snap.disk_percent is not None else "未启用",f"{snap.disk_used_gb or \"—\"} / {snap.disk_total_gb or \"—\"} GB"),"network":("已检测","网络适配器快照")}
  for key,(value,detail) in values.items(): self.cards[key].value.setText(value); self.cards[key].detail.setText(detail)
  self.dashboard_info.setText(snap.platform+"\\n设备："+snap.hostname+"\\n"+snap.note)
 def run_action(self,action):
  result=services.run_workflow_step(action); QMessageBox.information(self,"自动化中心",result.get("detail",result["status"]))
 def export_report(self):
  path,_=QFileDialog.getSaveFileName(self,"导出系统报告","wsc-system-report.json","JSON (*.json)")
  if path:
   try: QMessageBox.information(self,"报告已导出",services.export_system_report(path))
   except Exception as exc: QMessageBox.warning(self,"导出失败",str(exc))
 def backup(self):
  path,_=QFileDialog.getSaveFileName(self,"备份应用设置","wsc-settings.zip","ZIP (*.zip)")
  if path:
   try: QMessageBox.information(self,"备份完成",services.backup_settings(path))
   except Exception as exc: QMessageBox.warning(self,"备份未完成",str(exc))
def main():
 app=QApplication(sys.argv); app.setStyleSheet(STYLE); window=MainWindow(); window.show(); return app.exec()
if __name__=="__main__": raise SystemExit(main())