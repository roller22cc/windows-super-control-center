"""Safe, read-mostly V2 service layer."""
from __future__ import annotations
import json, os, platform, socket, subprocess, time, zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
try:
    import psutil
except Exception:
    psutil = None
APP_DIR = Path(os.getenv("APPDATA") or Path.home()) / "WindowsControlCenter"
SETTINGS_FILE = APP_DIR / "settings.json"

@dataclass
class HardwareSnapshot:
    platform: str
    hostname: str
    cpu_percent: Optional[float]
    logical_cpus: Optional[int]
    memory_percent: Optional[float]
    memory_used_gb: Optional[float]
    memory_total_gb: Optional[float]
    disk_percent: Optional[float]
    disk_used_gb: Optional[float]
    disk_total_gb: Optional[float]
    note: str

def hardware_snapshot() -> HardwareSnapshot:
    if psutil is None:
        return HardwareSnapshot(platform.platform(), platform.node(), None, None, None, None, None, None, None, None, "安装 psutil 以启用实时监控。")
    try:
        memory = psutil.virtual_memory()
        root = (os.getenv("SystemDrive", "C:") + chr(92)) if os.name == "nt" else "/"
        disk = psutil.disk_usage(root)
        return HardwareSnapshot(platform.platform(), platform.node(), float(psutil.cpu_percent(interval=0.1)), psutil.cpu_count(logical=True), float(memory.percent), round(memory.used/1024**3,2), round(memory.total/1024**3,2), float(disk.percent), round(disk.used/1024**3,2), round(disk.total/1024**3,2), "数据来自本机只读系统指标。")
    except Exception as exc:
        return HardwareSnapshot(platform.platform(), platform.node(), None, None, None, None, None, None, None, None, "硬件信息读取失败：" + str(exc))

def network_snapshot() -> Dict[str, Any]:
    data = {"hostname": socket.gethostname(), "addresses": [], "traffic": None}
    if psutil is not None:
        try:
            for name, entries in psutil.net_if_addrs().items():
                for item in entries:
                    if getattr(item, "family", None) in (socket.AF_INET, socket.AF_INET6): data["addresses"].append({"adapter": name, "address": item.address})
            counters = psutil.net_io_counters()
            data["traffic"] = {"sent_bytes": counters.bytes_sent, "received_bytes": counters.bytes_recv}
        except Exception as exc: data["error"] = str(exc)
    else: data["note"] = "安装 psutil 后可显示网卡地址和流量计数。"
    return data

def ping_host(host: str, count: int = 4) -> Dict[str, Any]:
    host = host.strip()
    if not host or len(host) > 253 or any(ch.isspace() for ch in host) or any(ch in host for ch in "&|;<>$()"): raise ValueError("请输入有效主机名或 IP，且不要包含命令字符。")
    count = max(1, min(int(count), 10))
    args = ["ping", "-n" if os.name == "nt" else "-c", str(count), host]
    if os.name != "nt": return {"host": host, "output": "Ping 功能当前仅在 Windows 中启用。"}
    result = subprocess.run(args, capture_output=True, text=True, timeout=15, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return {"host": host, "output": (result.stdout or result.stderr).strip()}

def maintenance_recommendations() -> List[Dict[str, str]]:
    snap = hardware_snapshot(); items = []
    if snap.disk_percent is not None and snap.disk_percent >= 90: items.append({"level":"warning","title":"系统盘空间紧张","detail":"使用 Windows 存储设置检查项目；删除前逐项确认。"})
    if snap.memory_percent is not None and snap.memory_percent >= 90: items.append({"level":"warning","title":"内存使用率较高","detail":"查看任务管理器，不建议结束未知进程。"})
    if not items: items.append({"level":"info","title":"未发现明显资源告警","detail":"这不是完整的系统健康认证。"})
    return items

def security_snapshot() -> Dict[str, str]:
    if os.name != "nt": return {"status":"unsupported","detail":"仅支持 Windows。"}
    def query(command):
        try:
            result = subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",command], capture_output=True, text=True, timeout=10, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return (result.stdout or result.stderr).strip() or "无返回数据"
        except Exception as exc: return "无法读取：" + str(exc)
    return {"defender":query("Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled | ConvertTo-Json -Compress"), "firewall":query("Get-NetFirewallProfile | Select-Object Name,Enabled | ConvertTo-Json -Compress"), "note":"只读状态；不会关闭安全防护。"}

def backup_settings(destination: str) -> str:
    if not SETTINGS_FILE.exists(): raise FileNotFoundError("尚无设置文件可备份。")
    target = Path(destination).expanduser()
    if target.suffix.lower() != ".zip": target = target / ("wsc-settings-" + time.strftime("%Y%m%d-%H%M%S") + ".zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(str(target), "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(str(SETTINGS_FILE), arcname="settings.json")
        archive.writestr("BACKUP-INFO.json", json.dumps({"scope":"应用设置文件","created_at":time.strftime("%Y-%m-%dT%H:%M:%S")}, ensure_ascii=False))
    return str(target)

ALLOWED_WORKFLOWS = {"open_task_manager":["taskmgr"], "open_device_manager":["devmgmt.msc"], "open_storage_settings":["explorer.exe","ms-settings:storagesense"], "open_windows_update":["explorer.exe","ms-settings:windowsupdate"]}
def run_workflow_step(action_id: str) -> Dict[str, str]:
    if action_id not in ALLOWED_WORKFLOWS: raise ValueError("工作流动作不在安全白名单中。")
    if os.name != "nt": return {"status":"unsupported","detail":"仅支持 Windows。"}
    subprocess.Popen(ALLOWED_WORKFLOWS[action_id], shell=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return {"status":"started","detail":action_id}

def game_session_snapshot() -> Dict[str, Any]:
    snap = hardware_snapshot()
    return {"mode":"monitor-only","cpu_percent":snap.cpu_percent,"memory_percent":snap.memory_percent,"note":"仅监控，不结束进程或更改电源计划。"}

def discover_plugins(plugin_dir: Optional[Path] = None) -> List[Dict[str, str]]:
    directory = plugin_dir or (APP_DIR / "plugins"); found = []
    if not directory.exists(): return found
    for manifest in sorted(directory.glob("*/plugin.json")):
        try:
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            if isinstance(payload, dict): found.append({"id":str(payload.get("id",manifest.parent.name)), "name":str(payload.get("name",manifest.parent.name)), "version":str(payload.get("version","0.0.0")), "status":"发现清单；未加载代码"})
        except (OSError, ValueError): found.append({"id":manifest.parent.name,"name":manifest.parent.name,"version":"?","status":"清单无效"})
    return found

def export_system_report(destination: str) -> str:
    report = {"hardware":asdict(hardware_snapshot()),"network":network_snapshot(),"maintenance":maintenance_recommendations(),"security":security_snapshot(),"generated_at":time.strftime("%Y-%m-%dT%H:%M:%S")}
    target = Path(destination).expanduser(); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8"); return str(target)