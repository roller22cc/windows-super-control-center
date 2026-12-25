# Windows Super Control Center

Windows 桌面控制与诊断工具。V4 专业版采用 Python + PySide6，提供 Windows 11 Fluent-inspired 桌面界面；原有 V3/Tkinter 入口继续保留，V4 不覆盖旧版启动入口。

> V4 当前处于预览和回归测试阶段。功能分支和预览构建不代表正式稳定版；请从 GitHub Releases 获取正式发布版本。

## V4 功能

- **系统概览**：CPU、内存、磁盘、系统与网络摘要。
- **硬件监控**：硬件清单、GPU 统一采集接口、可用的厂商遥测、GPU 历史采样与趋势。
- **维护中心**：Windows 系统管理入口和只读诊断。
- **网络诊断**：网络信息与连通性检查。
- **自动化中心**：受允许列表约束的任务及计划操作。
- **安全中心**：安全状态信息和安全确认机制。
- **游戏中心**：已知游戏进程识别、游戏会话记录及 CPU/内存指标。
- **备份中心**：应用配置备份与恢复。
- **插件管理**：管理插件清单元数据；当前不会导入或执行第三方插件代码。
- **报告中心**：导出 JSON 数据或自包含 HTML 性能报告，包含可用硬件、GPU、温度、网络与游戏会话摘要。

GPU 数据取决于显卡、驱动和厂商工具。当前不能提供的指标会标记为不可用，不会以估算值冒充实时遥测。FPS/帧时间采集不属于当前已验证功能。

## 环境要求

- Windows 10 / Windows 11
- V4 图形界面：Python 3.10 或更高版本
- 原版 V3/Tkinter 入口：Python 3.9 或更高版本
- `psutil` 用于可选的资源和进程信息
- `PySide6` 用于 V4 图形界面

## 运行 V4 预览版

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ui.txt
python wsc_v4.py
```

## 运行原版入口

```powershell
python -m pip install -r requirements.txt
python windows_control_center.py
```

也可以使用仓库中的批处理启动脚本启动原版应用。

## 安全边界

- 进程及硬件页面以只读监控为主，不会自动结束进程。
- 插件管理当前仅安装、读取和移除插件清单，不执行第三方插件代码。
- 自动化操作由允许列表限制；不接受任意命令作为计划任务。
- 不会自动删除用户文件、修改注册表或关闭 Windows 安全服务。
- 报告默认省略主机名、本机 IP、网卡名称、游戏名称、PID、命令行和用户目录；仅保留必要的聚合性能指标。
- 未配置有效 Authenticode 证书时，Windows EXE 保持未签名；SHA-256 校验和构建证明不等同于代码签名，也不会自动消除 SmartScreen 警告。

## 测试与安全自动化

GitHub Actions 对 Windows Server 2022 和 2025、Python 3.12 执行编译、V4 UI 启动和服务测试。该 CI 不替代 Windows 10/11 消费者设备实机验收。V4 预览构建和候选包会运行 pip-audit 依赖漏洞检查。CodeQL 会对 Python 代码执行定期和 PR 安全分析；Dependabot 每周检查 Python 与 GitHub Actions 依赖更新。

CI 通过不等同于在所有 Windows 10/11 设备、显卡驱动及安全软件组合上的实机验证，也不等同于独立渗透测试或安全认证。安全问题报告方式见 [SECURITY.md](SECURITY.md)。

## 发布与签名

正式版本、安装包和校验文件将通过 GitHub Releases 发布。代码签名政策见 [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md)。当前 V4 仍在预览阶段，未完成正式发布验收。

## 许可证

[MIT License](LICENSE)
