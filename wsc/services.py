"""Safe, read-mostly V4 service layer."""
from __future__ import annotations
import html, ipaddress, json, os, platform, re, socket, sqlite3, subprocess, tempfile, time, uuid, zipfile
from contextlib import contextmanager
from datetime import datetime, timedelta
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
try:
    import psutil
except Exception:
    psutil = None
APP_DIR = Path(os.getenv("APPDATA") or Path.home()) / "WindowsControlCenter"
SETTINGS_FILE = APP_DIR / "settings.json"
GAME_SESSIONS_DB = APP_DIR / "game-sessions.sqlite3"
SCHEDULE_FILE = APP_DIR / "scheduled-actions.json"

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



def hardware_inventory_snapshot() -> Dict[str, Any]:
    """Read basic CPU, motherboard, BIOS and physical-memory inventory via CIM."""
    if os.name != "nt":
        return {"available": False, "note": "硬件清单查询仅在 Windows 中启用。"}
    queries = {
        "cpu": "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed",
        "baseboard": "Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product,Version",
        "bios": "Get-CimInstance Win32_BIOS | Select-Object Manufacturer,SMBIOSBIOSVersion,ReleaseDate",
        "memory": "Get-CimInstance Win32_PhysicalMemory | Select-Object BankLabel,Capacity,Speed,Manufacturer,PartNumber"
    }
    result_data = {"available": True, "items": {}, "note": "只读硬件清单；部分 OEM 字段可能为空。"}
    for key, command in queries.items():
        try:
            result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                     command + " | ConvertTo-Json -Compress"],
                capture_output=True, text=True, timeout=12, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode != 0 or not result.stdout.strip():
                result_data["items"][key] = []
                continue
            payload = json.loads(result.stdout)
            rows = payload if isinstance(payload, list) else [payload]
            result_data["items"][key] = [row for row in rows if isinstance(row, dict)]
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, TypeError):
            result_data["items"][key] = []
    result_data["available"] = any(result_data["items"].values())
    return result_data


def _gpu_number(value: Any) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", ""))
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                return None
    return None


def _flatten_gpu_payload(value: Any) -> Dict[str, Any]:
    flattened = {}
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
            if not isinstance(item, (dict, list)):
                flattened[normalized] = item
            else:
                flattened.update(_flatten_gpu_payload(item))
    elif isinstance(value, list):
        for item in value:
            flattened.update(_flatten_gpu_payload(item))
    return flattened


def _normalize_gpu_metrics(name: str, raw: Dict[str, Any], provider: str) -> Dict[str, Any]:
    data = _flatten_gpu_payload(raw)
    def pick(*keys):
        for key in keys:
            value = data.get(re.sub(r"[^a-z0-9]", "", key.lower()))
            number = _gpu_number(value)
            if number is not None:
                return round(number, 2)
        return None
    return {
        "name": str(name or "Unknown GPU")[:160],
        "utilization_percent": pick("utilization", "gpu_util", "gpu_usage", "gfx_activity", "average_gfx_activity", "gpu_busy"),
        "memory_used_mb": pick("memory_used", "vram_used", "used_vram", "memory_used_mb"),
        "memory_total_mb": pick("memory_total", "vram_total", "total_vram", "memory_total_mb"),
        "temperature_c": pick("temperature", "temp", "edge_temperature", "gpu_temperature"),
        "power_w": pick("power", "power_w", "socket_power", "board_power"),
        "core_clock_mhz": pick("core_clock", "gfx_clock", "gpu_clock", "sclk"),
        "memory_clock_mhz": pick("memory_clock", "mem_clock", "mclk"),
        "provider": provider
    }


def gpu_snapshot() -> Dict[str, Any]:
    """Unified GPU inventory and best-effort telemetry across NVIDIA, AMD and Intel."""
    if os.name != "nt":
        return {"available": False, "telemetry": False, "devices": [],
                "note": "GPU 厂商遥测当前仅在 Windows 中启用。"}
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,clocks.gr,clocks.mem",
             "--format=csv,noheader,nounits"], capture_output=True, text=True,
            timeout=5, check=False, creationflags=creationflags)
        if result.returncode == 0 and result.stdout.strip():
            devices = []
            for line in result.stdout.splitlines():
                parts = [part.strip() for part in line.split(",")]
                if len(parts) >= 5:
                    raw = dict(zip(("name", "utilization", "memory_used", "memory_total",
                                    "temperature", "power", "core_clock", "memory_clock"), parts))
                    devices.append(_normalize_gpu_metrics(parts[0], raw, "NVIDIA"))
            if devices:
                return {"available": True, "telemetry": True, "provider": "NVIDIA",
                        "devices": devices, "note": "NVIDIA 实时遥测已连接。"}
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        result = subprocess.run(["amd-smi", "metric", "--gpu", "all", "--json"],
            capture_output=True, text=True, timeout=7, check=False, creationflags=creationflags)
        if result.returncode == 0 and result.stdout.strip():
            payload = json.loads(result.stdout)
            items = payload if isinstance(payload, list) else (
                payload.get("gpu_metrics", payload.get("gpus", [payload]))
                if isinstance(payload, dict) else [])
            devices = []
            for index, item in enumerate(items):
                if isinstance(item, dict):
                    flat = _flatten_gpu_payload(item)
                    name = next((str(v) for k, v in flat.items()
                                 if k in ("name", "productname", "marketname")), f"AMD GPU {index}")
                    devices.append(_normalize_gpu_metrics(name, item, "AMD SMI"))
            if devices:
                has_metrics = any(any(d.get(k) is not None for k in
                    ("utilization_percent", "memory_used_mb", "temperature_c", "power_w"))
                    for d in devices)
                return {"available": True, "telemetry": has_metrics, "provider": "AMD SMI",
                        "devices": devices,
                        "note": "AMD SMI 数据已读取。" if has_metrics else "已读取 AMD SMI 设备信息，但未返回可用实时指标。"}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, TypeError):
        pass
    command = ("Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,"
               "DriverVersion,Status,PNPDeviceID | ConvertTo-Json -Compress")
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=10, check=False, creationflags=creationflags)
        if result.returncode == 0 and result.stdout.strip():
            payload = json.loads(result.stdout)
            items = payload if isinstance(payload, list) else [payload]
            devices = []
            for item in items:
                if not isinstance(item, dict) or not item.get("Name"):
                    continue
                ram = item.get("AdapterRAM")
                name = str(item.get("Name", ""))[:160]
                vendor = "AMD" if re.search(r"amd|radeon", name, re.I) else (
                    "Intel" if re.search(r"intel|arc", name, re.I) else (
                    "NVIDIA" if re.search(r"nvidia|geforce|quadro", name, re.I) else "Windows"))
                devices.append({"name": name, "vendor": vendor,
                    "adapter_memory_bytes": ram if isinstance(ram, int) else None,
                    "driver_version": str(item.get("DriverVersion", "")),
                    "status": str(item.get("Status", "")),
                    "pnp_device_id": str(item.get("PNPDeviceID", ""))[:200],
                    "utilization_percent": None, "memory_used_mb": None,
                    "memory_total_mb": None, "temperature_c": None, "power_w": None,
                    "core_clock_mhz": None, "memory_clock_mhz": None})
            if devices:
                return {"available": True, "telemetry": False, "provider": "Windows WMI",
                        "devices": devices,
                        "note": "已统一识别 NVIDIA / AMD / Intel 适配器；实时指标需对应厂商遥测工具。"}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, TypeError):
        pass
    return {"available": False, "telemetry": False, "devices": [],
            "note": "未检测到可读取的 GPU 适配器或厂商遥测工具。"}



def disk_health_snapshot() -> Dict[str, Any]:
    """Query Windows physical-disk health metadata; never changes disk state."""
    if os.name != "nt":
        return {"available": False, "note": "磁盘健康查询仅在 Windows 中启用。"}
    command = ("Get-PhysicalDisk | Select-Object FriendlyName,MediaType,HealthStatus,"
               "OperationalStatus,Size | ConvertTo-Json -Compress")
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=12, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode != 0 or not result.stdout.strip():
            return {"available": False, "note": (result.stderr or "系统未返回物理磁盘健康信息。").strip()}
        payload = json.loads(result.stdout)
        devices = payload if isinstance(payload, list) else [payload]
        return {"available": True, "devices": devices}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {"available": False, "note": "无法读取磁盘健康信息：" + str(exc)}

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
    """Ping a validated IP address or DNS hostname without invoking a shell."""
    host = host.strip().rstrip(".")
    if not host or len(host) > 253 or host.startswith("-"):
        raise ValueError("请输入有效的 IP 地址或域名。")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        labels = host.split(".")
        valid = all(0 < len(label) <= 63 and re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?", label) for label in labels)
        if not valid:
            raise ValueError("域名格式无效。")
    count = max(1, min(int(count), 10))
    if os.name != "nt":
        return {"host": host, "output": "Ping 功能当前仅在 Windows 中启用。"}
    args = ["ping", "-n", str(count), host]
    result = subprocess.run(args, capture_output=True, text=True, timeout=15, check=False,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return {"host": host, "output": (result.stdout or result.stderr).strip()}


def maintenance_scan(max_items: int = 500) -> Dict[str, Any]:
    """Inventory selected temporary folders; never deletes or modifies files."""
    roots = []
    if os.name == "nt":
        for variable in ("TEMP", "TMP", "LOCALAPPDATA"):
            value = os.getenv(variable)
            if value:
                candidate = Path(value) / ("Temp" if variable == "LOCALAPPDATA" else "")
                if candidate.is_dir():
                    roots.append(candidate)
    else:
        import tempfile as _tempfile
        roots.append(Path(_tempfile.gettempdir()))
    found = []
    total = 0
    for root in roots:
        try:
            resolved_root = root.resolve()
            for item in resolved_root.iterdir():
                try:
                    if item.is_symlink() or not item.is_file():
                        continue
                    resolved = item.resolve()
                    if resolved.parent != resolved_root:
                        continue
                    size = item.stat().st_size
                    found.append({"name": item.name, "path": str(item), "size_bytes": size})
                    total += size
                    if len(found) >= max(1, min(int(max_items), 500)):
                        break
                except (OSError, PermissionError):
                    continue
        except (OSError, PermissionError):
            continue
    return {"mode": "preview-only", "files": found, "count": len(found),
            "total_bytes": total, "note": "仅列出临时目录的普通文件；未删除、未修改任何文件。"}

def startup_items_snapshot() -> Dict[str, Any]:
    """Read common per-user and machine Run keys; no registry writes."""
    if os.name != "nt":
        return {"available": False, "items": [], "note": "启动项读取仅支持 Windows。"}
    import winreg
    locations = [
        (winreg.HKEY_CURRENT_USER, r"Software\\Microsoft\\Windows\\CurrentVersion\\Run", "当前用户"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\\Microsoft\\Windows\\CurrentVersion\\Run", "本机")
    ]
    items = []
    for hive, key_path, scope in locations:
        try:
            with winreg.OpenKey(hive, key_path, 0, winreg.KEY_READ) as key:
                index = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, index)
                        items.append({"name": name, "command": str(value), "scope": scope})
                        index += 1
                    except OSError:
                        break
        except OSError:
            continue
    return {"available": True, "items": items, "note": "只读枚举 Run 注册表项；不代表恶意软件判定。"}

def verify_file_signature(file_path: str) -> Dict[str, Any]:
    """Check Authenticode status of a selected local file using a fixed PowerShell script."""
    target = Path(file_path).expanduser()
    if not target.is_file():
        raise FileNotFoundError("所选文件不存在。")
    if os.name != "nt":
        return {"available": False, "note": "数字签名检查仅支持 Windows。"}
    env = os.environ.copy()
    env["WSC_SIGNATURE_TARGET"] = str(target.resolve())
    script = "$s=Get-AuthenticodeSignature -LiteralPath $env:WSC_SIGNATURE_TARGET; [pscustomobject]@{Status=[string]$s.Status;Signer=$(if($s.SignerCertificate){$s.SignerCertificate.Subject}else{''});Message=$s.StatusMessage}|ConvertTo-Json -Compress"
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=15, check=False, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode != 0:
            return {"available": False, "note": (result.stderr or "签名检查失败。").strip()}
        return {"available": True, "result": json.loads(result.stdout)}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {"available": False, "note": "签名检查不可用：" + str(exc)}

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

def restore_settings(archive_path: str) -> str:
    """Restore only validated, size-bounded application settings from our backup ZIP."""
    archive_file = Path(archive_path).expanduser()
    if not archive_file.is_file():
        raise FileNotFoundError("找不到备份文件。")
    # Bound both compressed input and every member read; do not trust ZIP metadata alone.
    if archive_file.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("备份压缩文件超过 10 MB 安全限制。")
    try:
        with zipfile.ZipFile(str(archive_file), "r") as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if len(names) != len(set(names)):
                raise ValueError("备份包含重复文件名。")
            if set(names) != {"settings.json", "BACKUP-INFO.json"}:
                raise ValueError("备份结构不正确；仅允许设置文件和备份元数据。")
            info_entry = archive.getinfo("BACKUP-INFO.json")
            item = archive.getinfo("settings.json")
            if info_entry.file_size > 64 * 1024:
                raise ValueError("备份元数据超过 64 KB 安全限制。")
            if item.file_size > 5 * 1024 * 1024:
                raise ValueError("设置备份超过 5 MB 安全限制。")
            info = json.loads(archive.read(info_entry).decode("utf-8"))
            if not isinstance(info, dict) or info.get("scope") != "应用设置文件":
                raise ValueError("备份来源或范围不受支持。")
            payload = json.loads(archive.read(item).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("设置文件格式无效。")
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("备份文件损坏或格式无效。") from exc
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="wsc-settings-", suffix=".tmp", dir=str(SETTINGS_FILE.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, SETTINGS_FILE)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return str(SETTINGS_FILE)

ALLOWED_WORKFLOWS = {"open_task_manager":["taskmgr"], "open_device_manager":["mmc.exe", "devmgmt.msc"], "open_storage_settings":["explorer.exe","ms-settings:storagesense"], "open_windows_update":["explorer.exe","ms-settings:windowsupdate"]}

def validate_workflow_steps(steps: Any) -> List[str]:
    """Validate a small workflow against the fixed built-in action allowlist."""
    if not isinstance(steps, list) or not 1 <= len(steps) <= 20:
        raise ValueError("工作流必须包含 1 至 20 个步骤。")
    validated = []
    for action_id in steps:
        if not isinstance(action_id, str) or action_id not in ALLOWED_WORKFLOWS:
            raise ValueError("工作流包含未授权的动作。")
        validated.append(action_id)
    return validated

def save_workflow(destination: str, steps: Any) -> str:
    validated = validate_workflow_steps(steps)
    target = Path(destination).expanduser()
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"format": "wsc-workflow-v1", "steps": validated}
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(target)

def load_workflow(source: str) -> List[str]:
    target = Path(source).expanduser()
    if not target.is_file() or target.stat().st_size > 64 * 1024:
        raise ValueError("工作流文件不存在或超过 64 KB。")
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("工作流文件无法读取或 JSON 格式无效。") from exc
    if not isinstance(payload, dict) or payload.get("format") != "wsc-workflow-v1":
        raise ValueError("工作流格式或版本不受支持。")
    return validate_workflow_steps(payload.get("steps"))

def _launch_elevated_device_manager() -> bool:
    """Ask Windows for consent before launching the admin-only MMC snap-in."""
    import ctypes
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", "mmc.exe", "devmgmt.msc", None, 1
    )
    return int(result) > 32


def run_workflow_step(action_id: str) -> Dict[str, str]:
    """Launch one fixed, allowlisted Windows action without a command shell."""
    if action_id not in ALLOWED_WORKFLOWS:
        raise ValueError("工作流动作不在安全白名单中。")
    if os.name != "nt":
        return {"status": "unsupported", "detail": "仅支持 Windows。"}
    try:
        if action_id == "open_device_manager":
            # Device Manager may require elevation. Trigger the standard Windows UAC
            # consent prompt instead of failing with WinError 740.
            if not _launch_elevated_device_manager():
                return {"status": "error", "detail": "设备管理器启动被取消或被 Windows 拒绝；请在 UAC 提示中允许操作后重试。"}
        else:
            subprocess.Popen(ALLOWED_WORKFLOWS[action_id], shell=False)
        return {"status": "started", "detail": action_id}
    except OSError as exc:
        return {"status": "error", "detail": f"无法启动系统工具：{exc}"}


WORKFLOW_LOG_FILE = APP_DIR / "workflow-log.jsonl"


def _read_scheduled_actions() -> List[Dict[str, Any]]:
    if not SCHEDULE_FILE.is_file():
        return []
    try:
        payload = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            return []
        valid = []
        for item in payload[:200]:
            if not isinstance(item, dict):
                continue
            try:
                action_id = item.get("action_id")
                if action_id not in ALLOWED_WORKFLOWS:
                    continue
                run_at = datetime.fromisoformat(str(item.get("run_at", "")))
                valid.append({"id": str(item.get("id", ""))[:32],
                              "name": str(item.get("name", ""))[:80],
                              "action_id": action_id, "run_at": run_at.isoformat(),
                              "repeat": item.get("repeat") == "daily",
                              "enabled": item.get("enabled") is True})
            except (ValueError, TypeError):
                continue
        return valid
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []


def list_scheduled_actions() -> List[Dict[str, Any]]:
    return _read_scheduled_actions()


def add_scheduled_action(name: str, action_id: str, run_at: str, repeat: str = "once") -> Dict[str, Any]:
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        raise ValueError("任务名称必须为 1 至 80 个字符。")
    if action_id not in ALLOWED_WORKFLOWS:
        raise ValueError("计划任务动作不在安全白名单中。")
    if repeat not in ("once", "daily"):
        raise ValueError("仅支持一次性或每日重复。")
    try:
        scheduled = datetime.fromisoformat(run_at)
    except (TypeError, ValueError) as exc:
        raise ValueError("计划时间格式无效。") from exc
    now = datetime.now().astimezone()
    if scheduled.tzinfo is None:
        scheduled = scheduled.replace(tzinfo=now.tzinfo)
    if scheduled <= now:
        raise ValueError("计划时间必须晚于当前时间。")
    import secrets
    item = {"id": secrets.token_hex(6), "name": name.strip(), "action_id": action_id,
            "run_at": scheduled.isoformat(), "repeat": repeat, "enabled": True}
    items = _read_scheduled_actions()
    if len(items) >= 200:
        raise ValueError("计划任务最多保存 200 项。")
    items.append(item)
    SCHEDULE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    return item


def remove_scheduled_action(task_id: str) -> bool:
    items = _read_scheduled_actions()
    updated = [item for item in items if item["id"] != task_id]
    if len(updated) == len(items):
        return False
    SCHEDULE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_FILE.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def run_due_scheduled_actions(now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Run due allowlisted actions while the application is open; no OS background task is installed."""
    current = now or datetime.now().astimezone()
    items = _read_scheduled_actions()
    due = []
    changed = False
    for item in items:
        if not item["enabled"]:
            continue
        scheduled = datetime.fromisoformat(item["run_at"])
        if scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=current.tzinfo)
        if scheduled > current:
            continue
        due.append(item.copy())
        if item["repeat"]:
            next_time = scheduled + timedelta(days=1)
            while next_time <= current:
                next_time += timedelta(days=1)
            item["run_at"] = next_time.isoformat()
        else:
            item["enabled"] = False
        changed = True
    if changed:
        SCHEDULE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SCHEDULE_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    outcomes = []
    for item in due:
        try:
            result = run_workflow_step(item["action_id"])
        except Exception as exc:
            result = {"status": "error", "detail": str(exc)}
        record_workflow_run([item["action_id"]], [result])
        outcomes.append({"id": item["id"], "name": item["name"], **result})
    return outcomes


def record_workflow_run(steps: Any, results: Any) -> Dict[str, Any]:
    validated = validate_workflow_steps(steps)
    if not isinstance(results, list) or len(results) != len(validated):
        raise ValueError("工作流结果数量与步骤不匹配。")
    safe_results = []
    for result in results:
        if not isinstance(result, dict):
            raise ValueError("工作流结果格式无效。")
        safe_results.append({"status": str(result.get("status", "unknown"))[:24],
                             "detail": str(result.get("detail", ""))[:500]})
    record = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "success" if all(x["status"] in ("started", "success") for x in safe_results) else "partial_or_failed",
        "steps": validated, "results": safe_results,
    }
    WORKFLOW_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    existing_size = WORKFLOW_LOG_FILE.stat().st_size if WORKFLOW_LOG_FILE.exists() else 0
    if existing_size > 512 * 1024:
        rotated = WORKFLOW_LOG_FILE.with_suffix(".jsonl.old")
        try:
            if rotated.exists():
                rotated.unlink()
            WORKFLOW_LOG_FILE.replace(rotated)
        except OSError:
            pass
    with WORKFLOW_LOG_FILE.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record

def read_workflow_log(limit: int = 100) -> List[Dict[str, Any]]:
    if not WORKFLOW_LOG_FILE.is_file():
        return []
    try:
        lines = WORKFLOW_LOG_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    records = []
    for line in lines[-max(1, min(int(limit), 500)):]:
        try:
            item = json.loads(line)
            steps = validate_workflow_steps(item.get("steps"))
            results = item.get("results")
            if not isinstance(results, list) or len(results) != len(steps):
                continue
            clean_results = []
            for result in results:
                if not isinstance(result, dict):
                    raise ValueError("日志结果格式无效")
                clean_results.append({"status": str(result.get("status", "unknown"))[:24],
                                      "detail": str(result.get("detail", ""))[:500]})
            records.append({"timestamp": str(item.get("timestamp", ""))[:32],
                            "status": str(item.get("status", "unknown"))[:24],
                            "steps": steps, "results": clean_results})
        except (ValueError, TypeError, AttributeError):
            continue
    return records




def thermal_snapshot() -> Dict[str, Any]:
    """Return temperatures only when the OS/hardware monitoring backend exposes sensors."""
    if psutil is None:
        return {"available": False, "sensors": [], "cpu_frequency_mhz": None,
                "note": "需要 psutil；Windows 温度传感器还取决于主板及驱动是否公开。"}
    sensors = []
    try:
        reader = getattr(psutil, "sensors_temperatures", None)
        if callable(reader):
            for sensor_group, entries in (reader(fahrenheit=False) or {}).items():
                for entry in entries or []:
                    current = getattr(entry, "current", None)
                    if current is not None:
                        sensors.append({"group": str(sensor_group)[:80],
                                        "label": str(getattr(entry, "label", "") or sensor_group)[:100],
                                        "temperature_c": round(float(current), 1)})
    except (OSError, RuntimeError, NotImplementedError, AttributeError, TypeError, ValueError):
        pass
    frequency = None
    try:
        value = psutil.cpu_freq()
        if value and value.current:
            frequency = round(float(value.current), 0)
    except (OSError, RuntimeError, NotImplementedError, AttributeError, TypeError, ValueError):
        pass
    return {"available": bool(sensors or frequency is not None), "sensors": sensors[:64],
            "cpu_frequency_mhz": frequency,
            "note": ("传感器数据由硬件与驱动决定；未显示温度不代表温度为零。"
                     if not sensors else "仅显示硬件接口实际公开的温度传感器，不推测 CPU/GPU 温度。")}


def top_process_snapshot(limit: int = 8) -> Dict[str, Any]:
    """Return a bounded, read-only process memory snapshot; never changes process state."""
    if psutil is None:
        return {"available": False, "processes": [], "note": "安装 psutil 以启用进程监控。"}
    try:
        rows = []
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                info = proc.info
                memory = info.get("memory_info")
                rows.append({"pid": int(info.get("pid") or 0),
                             "name": str(info.get("name") or "未知")[:100],
                             "memory_mb": round(memory.rss / 1024**2, 1) if memory else 0.0})
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, AttributeError):
                continue
        rows.sort(key=lambda item: item["memory_mb"], reverse=True)
        return {"available": True, "processes": rows[:max(1, min(int(limit), 20))],
                "note": "按当前内存占用排序；只读监控，不结束进程。"}
    except Exception as exc:
        return {"available": False, "processes": [], "note": "进程清单读取失败：" + str(exc)}



_GAME_PROCESS_NAMES = {
    "cs2.exe": "Counter-Strike 2", "dota2.exe": "Dota 2",
    "valorant-win64-shipping.exe": "VALORANT",
    "league of legends.exe": "League of Legends",
    "fortniteclient-win64-shipping.exe": "Fortnite",
    "overwatch.exe": "Overwatch", "wow.exe": "World of Warcraft",
    "eldenring.exe": "Elden Ring", "cyberpunk2077.exe": "Cyberpunk 2077",
    "helldivers2.exe": "HELLDIVERS 2", "r5apex.exe": "Apex Legends",
    "rocketleague.exe": "Rocket League", "minecraft.exe": "Minecraft",
    "javaw.exe": "Java game (可能为 Minecraft)", "gta5.exe": "Grand Theft Auto V",
    "reddeadredemption2.exe": "Red Dead Redemption 2"
}



class GameSessionStore:
    """Local SQLite persistence for game session summaries."""
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path or GAME_SESSIONS_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS active_sessions (session_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS completed_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT UNIQUE NOT NULL, payload TEXT NOT NULL)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(str(self.db_path), timeout=5)
        try:
            yield db
            db.commit()
        finally:
            db.close()

    def sync(self, active: Any, ended: Any) -> None:
        with self._connection() as db:
            for item in active if isinstance(active, list) else []:
                if isinstance(item, dict) and item.get("session_id"):
                    db.execute("INSERT INTO active_sessions VALUES(?,?) ON CONFLICT(session_id) DO UPDATE SET payload=excluded.payload", (item["session_id"], json.dumps(item, ensure_ascii=False)))
            for item in ended if isinstance(ended, list) else []:
                if isinstance(item, dict) and item.get("session_id"):
                    db.execute("INSERT OR IGNORE INTO completed_sessions(session_id,payload) VALUES(?,?)", (item["session_id"], json.dumps(item, ensure_ascii=False)))
                    db.execute("DELETE FROM active_sessions WHERE session_id=?", (item["session_id"],))

    def _read(self, sql: str, params=()):
        with self._connection() as db:
            rows = db.execute(sql, params).fetchall()
        result = []
        for (raw,) in rows:
            try:
                value = json.loads(raw)
                if isinstance(value, dict):
                    result.append(value)
            except (TypeError, json.JSONDecodeError):
                continue
        return result

    def load_active(self):
        return self._read("SELECT payload FROM active_sessions")

    def list_completed(self, limit: int = 100):
        return self._read("SELECT payload FROM completed_sessions ORDER BY id DESC LIMIT ?", (max(1, min(int(limit), 500)),))


class GpuTelemetryStore:
    """Bounded local history for real GPU telemetry; unavailable values remain NULL."""
    @contextmanager
    def _connection(self):
        db = sqlite3.connect(str(self.db_path), timeout=5)
        try:
            yield db
            db.commit()
        finally:
            db.close()

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path or GAME_SESSIONS_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS gpu_samples (id INTEGER PRIMARY KEY AUTOINCREMENT, sampled_at TEXT NOT NULL, device_name TEXT NOT NULL, provider TEXT NOT NULL, utilization_percent REAL, memory_percent REAL, temperature_c REAL, power_w REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_gpu_samples_device_id ON gpu_samples(device_name, id)")

    def record(self, snapshot: Any, sampled_at: Optional[str] = None) -> int:
        if not isinstance(snapshot, dict):
            return 0
        rows = []
        for device in snapshot.get("devices", []):
            if not isinstance(device, dict):
                continue
            name = str(device.get("name") or "Unknown GPU")[:160]
            utilization = device.get("utilization_percent")
            used, total = device.get("memory_used_mb"), device.get("memory_total_mb")
            memory_percent = None
            if isinstance(used, (int, float)) and isinstance(total, (int, float)) and total > 0:
                memory_percent = round(max(0.0, min(100.0, used / total * 100.0)), 2)
            def valid(value):
                return float(value) if isinstance(value, (int, float)) and 0 <= float(value) <= 1000000 else None
            rows.append((sampled_at or datetime.now().astimezone().isoformat(), name,
                         str(device.get("provider") or snapshot.get("provider") or "Unknown")[:40],
                         valid(utilization), memory_percent, valid(device.get("temperature_c")),
                         valid(device.get("power_w"))))
        if not rows:
            return 0
        with self._connection() as db:
            db.executemany("INSERT INTO gpu_samples(sampled_at,device_name,provider,utilization_percent,memory_percent,temperature_c,power_w) VALUES(?,?,?,?,?,?,?)", rows)
            db.execute("DELETE FROM gpu_samples WHERE id NOT IN (SELECT id FROM gpu_samples ORDER BY id DESC LIMIT 2000)")
        return len(rows)

    def list_history(self, device_name: str, limit: int = 60):
        limit = max(2, min(int(limit), 500))
        with self._connection() as db:
            rows = db.execute("SELECT sampled_at, utilization_percent, memory_percent, temperature_c, power_w FROM gpu_samples WHERE device_name=? ORDER BY id DESC LIMIT ?", (str(device_name)[:160], limit)).fetchall()
        return [{"sampled_at": row[0], "utilization_percent": row[1], "memory_percent": row[2], "temperature_c": row[3], "power_w": row[4]} for row in reversed(rows)]

    def devices(self):
        with self._connection() as db:
            rows = db.execute("SELECT device_name, MAX(id) FROM gpu_samples GROUP BY device_name ORDER BY MAX(id) DESC").fetchall()
        return [row[0] for row in rows]

class GameSessionTracker:
    """In-memory game session state machine; it never launches or terminates processes."""
    def __init__(self, restored_active=None):
        self.active = {}
        self.completed = []
        for item in restored_active or []:
            if isinstance(item, dict) and item.get("session_id") and item.get("pid") and item.get("name"):
                restored = dict(item)
                restored.setdefault("cpu_percent_sum", 0.0)
                restored.setdefault("memory_percent_sum", 0.0)
                restored.setdefault("gpu_samples", 0)
                restored.setdefault("game_cpu_percent_sum", 0.0)
                restored.setdefault("game_memory_percent_sum", 0.0)
                restored.setdefault("game_metric_samples", 0)
                restored.setdefault("samples", 0)
                self.active[(int(restored["pid"]), str(restored["name"]))] = restored

    def update(self, running_games: Any, cpu_percent: Optional[float] = None,
               memory_percent: Optional[float] = None, gpu: Optional[Dict[str, Any]] = None,
               now: Optional[datetime] = None, game_metrics: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        now = now or datetime.now().astimezone()
        detected = {}
        for game in running_games if isinstance(running_games, list) else []:
            if not isinstance(game, dict):
                continue
            name = str(game.get("name") or "").strip()[:100]
            pid = game.get("pid")
            if name and isinstance(pid, int) and pid > 0:
                detected[(pid, name)] = {"pid": pid, "name": name}
        started, ended = [], []
        for key, game in detected.items():
            if key not in self.active:
                self.active[key] = {
                    "session_id": uuid.uuid4().hex, "pid": game["pid"], "name": game["name"],
                    "started_at": now.isoformat(), "samples": 0,
                    "cpu_percent_sum": 0.0, "memory_percent_sum": 0.0,
                    "gpu_samples": 0, "game_cpu_percent_sum": 0.0,
                    "game_memory_percent_sum": 0.0, "game_metric_samples": 0
                }
                started.append(game["name"])
            session = self.active[key]
            if isinstance(cpu_percent, (int, float)) and 0 <= cpu_percent <= 100:
                session["cpu_percent_sum"] += float(cpu_percent)
            if isinstance(memory_percent, (int, float)) and 0 <= memory_percent <= 100:
                session["memory_percent_sum"] += float(memory_percent)
            session["samples"] += 1
            if isinstance(gpu, dict) and gpu.get("telemetry"):
                session["gpu_samples"] += 1
            metric = next((item for item in (game_metrics or [])
                           if isinstance(item, dict) and item.get("pid") == game["pid"]), None)
            if metric:
                cpu_value = metric.get("cpu_percent")
                memory_value = metric.get("memory_percent")
                if isinstance(cpu_value, (int, float)) and 0 <= cpu_value <= 100:
                    session["game_cpu_percent_sum"] += float(cpu_value)
                if isinstance(memory_value, (int, float)) and 0 <= memory_value <= 100:
                    session["game_memory_percent_sum"] += float(memory_value)
                session["game_metric_samples"] += 1
        for key in list(self.active):
            if key not in detected:
                session = self.active.pop(key)
                session["ended_at"] = now.isoformat()
                count = max(1, session["samples"])
                session["average_cpu_percent"] = round(session["cpu_percent_sum"] / count, 2)
                session["average_memory_percent"] = round(session["memory_percent_sum"] / count, 2)
                metric_count = max(1, session.get("game_metric_samples", 0))
                session["average_game_cpu_percent"] = round(session.get("game_cpu_percent_sum", 0.0) / metric_count, 2)
                session["average_game_memory_percent"] = round(session.get("game_memory_percent_sum", 0.0) / metric_count, 2)
                session["cpu_percent_sum"] = round(session["cpu_percent_sum"], 2)
                session["memory_percent_sum"] = round(session["memory_percent_sum"], 2)
                ended.append(session)
                self.completed.append(session)
        self.completed = self.completed[-100:]
        return {"active": list(self.active.values()), "started": started,
                "ended": ended, "completed_count": len(self.completed)}


def game_process_metrics_snapshot(running_games: Any) -> Dict[str, Any]:
    """Read per-game process CPU and memory metrics without process control."""
    if psutil is None:
        return {"available": False, "processes": [], "note": "安装 psutil 后可读取游戏进程资源占用。"}
    rows = []
    cpu_count = max(1, psutil.cpu_count(logical=True) or 1)
    for game in running_games if isinstance(running_games, list) else []:
        if not isinstance(game, dict):
            continue
        pid = game.get("pid")
        name = str(game.get("name") or "")[:100]
        if not isinstance(pid, int) or pid <= 0 or not name:
            continue
        try:
            proc = psutil.Process(pid)
            cpu_raw = proc.cpu_percent(interval=None)
            memory = proc.memory_info()
            memory_percent = proc.memory_percent()
            rows.append({"pid": pid, "name": name,
                "cpu_percent": round(max(0.0, min(100.0, float(cpu_raw) / cpu_count)), 2),
                "memory_percent": round(max(0.0, min(100.0, float(memory_percent))), 2),
                "memory_mb": round(max(0, int(memory.rss)) / (1024 * 1024), 1)})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError, ValueError):
            continue
    return {"available": True, "processes": rows,
            "note": "CPU 为整机逻辑处理器总量归一化占比；进程退出或权限不足时跳过。"}


def game_process_snapshot() -> Dict[str, Any]:
    """Detect a conservative set of known games by executable name/path; read-only."""
    if psutil is None:
        return {"available": False, "running_games": [], "note": "安装 psutil 后可识别游戏进程。"}
    running = []
    seen = set()
    try:
        for proc in psutil.process_iter(["pid", "name", "exe"]):
            try:
                info = proc.info
                name = str(info.get("name") or "").lower()
                exe = str(info.get("exe") or "").lower()
                label = _GAME_PROCESS_NAMES.get(name)
                if not label and "\\steamapps\\common\\" in exe:
                    folder = exe.split("\\steamapps\\common\\", 1)[1].split("\\\\", 1)[0]
                    if folder and folder.lower() not in ("steamworks shared", "steam"):
                        label = folder.replace("_", " ")[:80] + " (Steam)"
                if label and (info.get("pid"), label) not in seen:
                    seen.add((info.get("pid"), label))
                    running.append({"pid": int(info.get("pid") or 0), "name": label,
                                    "executable": name[:100]})
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, AttributeError):
                continue
        return {"available": True, "running_games": running[:50],
                "note": "根据已知游戏进程名及 Steam 安装目录识别；未识别的游戏不会被推断。"}
    except Exception as exc:
        return {"available": False, "running_games": [], "note": "游戏进程检测失败：" + str(exc)}


def export_performance_report(destination: str, cpu_memory_samples: Any = None,
                              network_samples: Any = None, game_sessions: Any = None) -> str:
    """Export a bounded JSON snapshot; process command lines and personal file paths are excluded."""
    def clean_samples(value: Any) -> List[Dict[str, float]]:
        if not isinstance(value, list):
            return []
        cleaned = []
        for item in value[-300:]:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                continue
            try:
                a, b = float(item[0]), float(item[1])
                if not (0 <= a <= 1000000 and 0 <= b <= 1000000):
                    continue
                cleaned.append({"first": round(a, 2), "second": round(b, 2)})
            except (TypeError, ValueError, OverflowError):
                continue
        return cleaned
    game_snapshot = game_process_snapshot()
    report = {
        "schema_version": 1,
        "generated_at": datetime.now().astimezone().isoformat(),
        "hardware": _privacy_safe_hardware(hardware_snapshot()),
        "gpu": _privacy_safe_gpu(gpu_snapshot()),
        "thermal": thermal_snapshot(),
        "game_detection": {
            "available": bool(game_snapshot.get("available")),
            "running_game_count": len(game_snapshot.get("running_games", [])),
            "privacy_note": "未导出进程名称、PID 或命令行。",
        },
        "game_sessions": _privacy_safe_game_sessions(game_sessions),
        "cpu_memory_samples": clean_samples(cpu_memory_samples),
        "network_samples_kb_s": clean_samples(network_samples),
        "privacy": "仅包含系统资源与已识别游戏进程摘要；不包含命令行、用户名或文件内容。"
    }
    target = Path(destination).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if target.suffix.lower() in (".html", ".htm"):
        safe_json = html.escape(serialized)
        document = (
            "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>Windows Super Control Center - 性能报告</title>"
            "<style>body{max-width:1100px;margin:40px auto;padding:0 20px;background:#f5f7fb;color:#172033;font-family:Segoe UI,system-ui,sans-serif}"
            "main{background:white;border:1px solid #dce3ed;border-radius:16px;padding:24px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f4f8;padding:18px;border-radius:10px;font:13px/1.55 Consolas,monospace}"
            "@media(prefers-color-scheme:dark){body{background:#111827;color:#e5e7eb}main{background:#1f2937;border-color:#374151}pre{background:#111827}}</style></head><body><main>"
            "<h1>Windows Super Control Center</h1><p>性能诊断报告 · "
            + html.escape(str(report["generated_at"])) + "</p><pre>" + safe_json + "</pre></main></body></html>"
        )
        target.write_text(document, encoding="utf-8")
    else:
        target.write_text(serialized, encoding="utf-8")
    return str(target)


def game_session_snapshot() -> Dict[str, Any]:
    snap = hardware_snapshot()
    return {"mode":"monitor-only","cpu_percent":snap.cpu_percent,"memory_percent":snap.memory_percent,"note":"仅监控，不结束进程或更改电源计划。"}


def _validate_plugin_manifest(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("插件清单必须是 JSON 对象。")
    plugin_id = payload.get("id")
    name = payload.get("name")
    version = payload.get("version")
    if not isinstance(plugin_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", plugin_id):
        raise ValueError("插件 ID 只能包含小写字母、数字、点、下划线和连字符。")
    if not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise ValueError("插件名称无效。")
    if not isinstance(version, str) or not re.fullmatch(r"[0-9A-Za-z.+_-]{1,40}", version):
        raise ValueError("插件版本号无效。")
    permissions = payload.get("permissions", [])
    if not isinstance(permissions, list) or any(not isinstance(p, str) or len(p) > 80 for p in permissions):
        raise ValueError("插件权限声明格式无效。")
    return {"id": plugin_id, "name": name.strip(), "version": version,
            "description": str(payload.get("description", ""))[:500],
            "permissions": permissions[:20]}

def install_plugin_manifest(source: str) -> Dict[str, str]:
    """Install metadata only. Never imports or executes plugin code."""
    source_path = Path(source).expanduser()
    if not source_path.is_file() or source_path.stat().st_size > 64 * 1024:
        raise ValueError("插件清单不存在或超过 64 KB。")
    try:
        payload = json.loads(source_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("插件清单不是有效 UTF-8 JSON。") from exc
    manifest = _validate_plugin_manifest(payload)
    plugins_root = APP_DIR / "plugins"
    if plugins_root.is_symlink():
        raise ValueError("拒绝写入符号链接插件根目录。")
    plugins_root.mkdir(parents=True, exist_ok=True)
    root = plugins_root.resolve()
    plugin_dir = plugins_root / manifest["id"]
    if plugin_dir.is_symlink():
        raise ValueError("拒绝写入符号链接插件目录。")
    plugin_dir.mkdir(exist_ok=True)
    if plugin_dir.resolve().parent != root:
        raise ValueError("插件路径超出插件目录。")
    target = plugin_dir / "plugin.json"
    if target.is_symlink():
        raise ValueError("拒绝覆盖符号链接插件清单。")
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"id": manifest["id"], "name": manifest["name"], "status": "仅安装清单；未加载代码"}

def uninstall_plugin_manifest(plugin_id: str) -> str:
    """Remove only the selected plugin.json and its now-empty directory."""
    if not isinstance(plugin_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", plugin_id):
        raise ValueError("插件 ID 无效。")
    root = (APP_DIR / "plugins").resolve()
    folder = APP_DIR / "plugins" / plugin_id
    if folder.is_symlink():
        raise ValueError("拒绝处理符号链接插件目录。")
    resolved = folder.resolve()
    if resolved.parent != root:
        raise ValueError("插件路径超出插件目录。")
    manifest = folder / "plugin.json"
    if not manifest.is_file() or manifest.is_symlink():
        raise FileNotFoundError("找不到该插件的清单文件。")
    manifest.unlink()
    try:
        folder.rmdir()
    except OSError:
        pass
    return plugin_id

def discover_plugins(plugin_dir: Optional[Path] = None) -> List[Dict[str, str]]:
    directory = plugin_dir or (APP_DIR / "plugins")
    found = []
    if not directory.exists():
        return found
    if directory.is_symlink():
        return [{"id": "", "name": "plugins", "version": "?", "status": "拒绝扫描符号链接插件目录"}]
    root = directory.resolve()
    for manifest_path in sorted(directory.glob("*/plugin.json")):
        try:
            if manifest_path.parent.is_symlink() or manifest_path.parent.resolve().parent != root:
                raise ValueError("插件目录为符号链接或路径超出插件根目录。")
            if manifest_path.is_symlink() or manifest_path.stat().st_size > 64 * 1024:
                raise ValueError("清单文件无效或超过 64 KB。")
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            item = _validate_plugin_manifest(payload)
            if manifest_path.parent.name != item["id"]:
                raise ValueError("插件目录名称与清单 ID 不匹配。")
            found.append({"id": item["id"], "name": item["name"], "version": item["version"],
                          "status": "发现清单；未加载代码",
                          "permissions": ", ".join(item["permissions"]) or "未声明"})
        except (OSError, ValueError) as exc:
            found.append({"id": manifest_path.parent.name, "name": manifest_path.parent.name,
                          "version": "?", "status": "清单无效：" + str(exc)})
    return found

def _privacy_safe_hardware(snapshot: HardwareSnapshot) -> Dict[str, Any]:
    """Return hardware metrics without host identifiers or machine-specific paths."""
    data = asdict(snapshot)
    data["hostname"] = "[已隐藏]"
    return data


def _privacy_safe_gpu(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Remove device instance identifiers that may be unique to a machine."""
    if not isinstance(snapshot, dict):
        return {"available": False, "telemetry": False, "devices": []}
    result = {key: value for key, value in snapshot.items() if key != "devices"}
    result["devices"] = []
    for device in snapshot.get("devices", []):
        if not isinstance(device, dict):
            continue
        result["devices"].append({
            key: value for key, value in device.items()
            if key not in {"pnp_device_id", "serial_number", "device_id"}
        })
    return result


def _privacy_safe_disks(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Keep health attributes but omit device names and hardware identifiers."""
    if not isinstance(snapshot, dict):
        return {"available": False}
    if not isinstance(snapshot.get("devices"), list):
        return {key: value for key, value in snapshot.items() if key != "devices"}
    fields = {"MediaType", "HealthStatus", "OperationalStatus", "Size"}
    return {
        "available": bool(snapshot.get("available")),
        "devices": [
            {key: value for key, value in row.items() if key in fields}
            for row in snapshot["devices"] if isinstance(row, dict)
        ],
        **({"note": snapshot["note"]} if isinstance(snapshot.get("note"), str) else {}),
    }


def _privacy_safe_network(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Keep aggregate traffic only; do not export local IPs, adapter names or hostname."""
    traffic = snapshot.get("traffic")
    safe_traffic = None
    if isinstance(traffic, dict):
        safe_traffic = {"sent_bytes": traffic.get("sent_bytes"),
                        "received_bytes": traffic.get("received_bytes")}
    return {"addresses": [], "traffic": safe_traffic,
            "privacy_note": "已省略主机名、网卡名称和本机 IP 地址。"}


def _privacy_safe_game_sessions(value: Any) -> Dict[str, Any]:
    """Export aggregate session metrics without process IDs or game titles."""
    value = value if isinstance(value, dict) else {}
    safe = {}
    fields = ("started_at", "ended_at", "duration_seconds", "samples",
              "average_cpu_percent", "average_memory_percent",
              "average_game_cpu_percent", "average_game_memory_percent")
    for key in ("active", "completed"):
        rows = value.get(key, [])
        safe[key] = [
            {field: row[field] for field in fields
             if field in row and isinstance(row[field], (str, int, float, type(None)))}
            for row in rows[-100:] if isinstance(row, dict)
        ] if isinstance(rows, list) else []
    return safe


def export_system_report(destination: str) -> str:
    """Export a privacy-minimized system report; local identifiers are excluded by default."""
    report = {
        "schema_version": 1,
        "hardware": _privacy_safe_hardware(hardware_snapshot()),
        "network": _privacy_safe_network(network_snapshot()),
        "maintenance": maintenance_recommendations(),
        "security": security_snapshot(),
        "gpu": _privacy_safe_gpu(gpu_snapshot()),
        "disk_health": _privacy_safe_disks(disk_health_snapshot()),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "privacy": "默认省略主机名、本机 IP、网卡名称、用户目录和进程命令行。",
    }
    target = Path(destination).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(target)