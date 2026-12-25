"""V4 service tests for data contracts, input validation and safe restore."""
import json, tempfile, unittest, zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from wsc import services

class V4ServiceTests(unittest.TestCase):
    def test_hardware_snapshot_contract(self):
        item=services.hardware_snapshot()
        self.assertTrue(item.platform); self.assertTrue(item.hostname)
    def test_gpu_telemetry_store_records_and_bounds_history(self):
        with tempfile.TemporaryDirectory() as folder:
            store = services.GpuTelemetryStore(Path(folder) / "gpu.sqlite3")
            snapshot = {"provider": "NVIDIA", "devices": [{"name": "GPU Test",
                "provider": "NVIDIA", "utilization_percent": 55.0, "memory_used_mb": 2048.0,
                "memory_total_mb": 8192.0, "temperature_c": 65.0, "power_w": 120.0}]}
            self.assertEqual(store.record(snapshot), 1)
            rows = store.list_history("GPU Test", 10)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["memory_percent"], 25.0)
            self.assertEqual(rows[0]["temperature_c"], 65.0)
            self.assertEqual(store.devices(), ["GPU Test"])

    def test_gpu_telemetry_store_preserves_missing_metrics_as_null(self):
        with tempfile.TemporaryDirectory() as folder:
            store = services.GpuTelemetryStore(Path(folder) / "gpu.sqlite3")
            store.record({"provider": "WMI", "devices": [{"name": "Intel GPU",
                "utilization_percent": None, "temperature_c": None}]})
            row = store.list_history("Intel GPU", 10)[0]
            self.assertIsNone(row["utilization_percent"])
            self.assertIsNone(row["temperature_c"])

    def test_gpu_metric_normalizer_handles_amd_metrics(self):
        raw = {"average_gfx_activity": 42, "vram_used": 2048, "vram_total": 8192,
               "edge_temperature": 63, "socket_power": 120}
        result = services._normalize_gpu_metrics("AMD Radeon Test", raw, "AMD SMI")
        self.assertEqual(result["utilization_percent"], 42.0)
        self.assertEqual(result["memory_used_mb"], 2048.0)
        self.assertEqual(result["temperature_c"], 63.0)
        self.assertEqual(result["power_w"], 120.0)

    def test_gpu_snapshot_reports_intel_inventory_without_fake_telemetry(self):
        class Result:
            def __init__(self, returncode, stdout=""):
                self.returncode, self.stdout, self.stderr = returncode, stdout, ""
        payload = json.dumps({"Name": "Intel(R) Arc(TM) Graphics", "AdapterRAM": 8589934592,
                              "DriverVersion": "1.0", "Status": "OK", "PNPDeviceID": "PCI\\\\VEN_8086"})
        with patch.object(services.os, "name", "nt"), patch.object(
            services.subprocess, "run", side_effect=[Result(1), Result(1), Result(0, payload)]
        ):
            result = services.gpu_snapshot()
        self.assertTrue(result["available"])
        self.assertFalse(result["telemetry"])
        self.assertEqual(result["devices"][0]["vendor"], "Intel")
        self.assertIsNone(result["devices"][0]["temperature_c"])

    def test_gpu_snapshot_falls_back_to_windows_adapter_inventory(self):
        class Result:
            def __init__(self, returncode, stdout=""):
                self.returncode = returncode
                self.stdout = stdout
                self.stderr = ""
        payload = json.dumps({"Name": "Intel(R) UHD Graphics", "AdapterRAM": 1073741824,
                              "DriverVersion": "1.2.3", "Status": "OK", "PNPDeviceID": "PCI\\\\VEN_8086"})
        with patch.object(services.os, "name", "nt"), patch.object(
            services.subprocess, "run", side_effect=[Result(1), Result(1), Result(0, payload)]
        ):
            result = services.gpu_snapshot()
        self.assertTrue(result["available"])
        self.assertEqual(result["provider"], "Windows WMI")
        self.assertFalse(result["telemetry"])
        self.assertEqual(result["devices"][0]["name"], "Intel(R) UHD Graphics")


    def test_hardware_inventory_contract_and_non_windows_fallback(self):
        with patch.object(services.os, "name", "posix"):
            result = services.hardware_inventory_snapshot()
        self.assertFalse(result["available"])
        self.assertIn("note", result)

    def test_scheduled_action_validation_and_persistence(self):
        from datetime import datetime, timedelta
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scheduled-actions.json"
            with patch.object(services, "SCHEDULE_FILE", path):
                future = (datetime.now().astimezone() + timedelta(hours=2)).isoformat()
                item = services.add_scheduled_action("Open task manager", "open_task_manager", future)
                self.assertEqual(services.list_scheduled_actions()[0]["id"], item["id"])
                self.assertTrue(services.remove_scheduled_action(item["id"]))
                with self.assertRaises(ValueError):
                    services.add_scheduled_action("Bad", "cmd.exe", future)

    def test_due_one_time_schedule_runs_allowlisted_action_once(self):
        from datetime import datetime, timedelta
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scheduled-actions.json"
            log = Path(folder) / "history.jsonl"
            past = (datetime.now().astimezone() - timedelta(minutes=1)).isoformat()
            with patch.object(services, "SCHEDULE_FILE", path), patch.object(
                services, "WORKFLOW_LOG_FILE", log
            ), patch.object(services, "run_workflow_step", return_value={"status":"started","detail":"ok"}) as run:
                path.write_text(json.dumps([{"id":"abc123","name":"test","action_id":"open_task_manager",
                    "run_at":past,"repeat":False,"enabled":True}]), encoding="utf-8")
                outcomes = services.run_due_scheduled_actions()
                self.assertEqual(len(outcomes), 1)
                self.assertEqual(services.run_due_scheduled_actions(), [])
                run.assert_called_once()



    def test_thermal_snapshot_reports_unavailable_sensors_without_fake_values(self):
        with patch.object(services, "psutil", None):
            result = services.thermal_snapshot()
        self.assertFalse(result["available"])
        self.assertEqual(result["sensors"], [])
        self.assertIsNone(result["cpu_frequency_mhz"])

    def test_top_process_snapshot_is_bounded_and_read_only(self):
        result = services.top_process_snapshot(3)
        self.assertIn("processes", result)
        self.assertLessEqual(len(result["processes"]), 3)
        self.assertIn("note", result)



    def test_game_process_metrics_snapshot_contract(self):
        fake_proc = type("Proc", (), {
            "cpu_percent": lambda self, interval=None: 160.0,
            "memory_info": lambda self: type("Mem", (), {"rss": 104857600})(),
            "memory_percent": lambda self: 2.5
        })()
        fake_psutil = type("Psutil", (), {
            "cpu_count": staticmethod(lambda logical=True: 8),
            "Process": staticmethod(lambda pid: fake_proc)
        })()
        with patch.object(services, "psutil", fake_psutil):
            result = services.game_process_metrics_snapshot([{"pid": 42, "name": "Test Game"}])
        self.assertTrue(result["available"])
        self.assertEqual(result["processes"][0]["cpu_percent"], 20.0)
        self.assertEqual(result["processes"][0]["memory_percent"], 2.5)
        self.assertEqual(result["processes"][0]["memory_mb"], 100.0)

    def test_game_session_tracker_aggregates_per_game_metrics(self):
        tracker = services.GameSessionTracker()
        games = [{"pid": 42, "name": "Test Game"}]
        metric = [{"pid": 42, "cpu_percent": 30.0, "memory_percent": 4.0}]
        tracker.update(games, 50, 60, game_metrics=metric)
        tracker.update(games, 50, 60, game_metrics=metric)
        result = tracker.update([], 0, 0)
        self.assertEqual(result["ended"][0]["average_game_cpu_percent"], 30.0)
        self.assertEqual(result["ended"][0]["average_game_memory_percent"], 4.0)

    def test_game_session_store_persists_active_and_completed_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            store = services.GameSessionStore(Path(folder) / "sessions.sqlite3")
            active = {"session_id": "session-1", "pid": 123, "name": "Test Game", "samples": 2}
            store.sync([active], [])
            self.assertEqual(store.load_active()[0]["session_id"], "session-1")
            completed = dict(active, ended_at="2026-01-01T10:10:00+00:00", average_cpu_percent=25.0)
            store.sync([], [completed])
            self.assertEqual(store.load_active(), [])
            self.assertEqual(store.list_completed(10)[0]["name"], "Test Game")
            store.sync([], [completed])
            self.assertEqual(len(store.list_completed(10)), 1)

    def test_game_session_tracker_restores_active_session(self):
        restored = {'session_id': 'resume-1', 'pid': 77, 'name': 'Persisted Game', 'samples': 4}
        tracker = services.GameSessionTracker([restored])
        result = tracker.update([{'pid': 77, 'name': 'Persisted Game'}], 20, 30)
        self.assertEqual(result['started'], [])
        self.assertEqual(result['active'][0]['session_id'], 'resume-1')

    def test_game_session_tracker_detects_start_and_end_and_averages(self):
        tracker = services.GameSessionTracker()
        start = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
        game = [{"pid": 123, "name": "Test Game"}]
        first = tracker.update(game, 40, 50, now=start)
        self.assertEqual(first["started"], ["Test Game"])
        tracker.update(game, 60, 70, now=start + timedelta(seconds=3))
        ended = tracker.update([], 0, 0, now=start + timedelta(seconds=6))
        self.assertEqual(len(ended["ended"]), 1)
        self.assertEqual(ended["ended"][0]["samples"], 2)
        self.assertEqual(ended["ended"][0]["average_cpu_percent"], 50.0)
        self.assertEqual(ended["ended"][0]["average_memory_percent"], 60.0)

    def test_game_session_tracker_ignores_invalid_process_records(self):
        tracker = services.GameSessionTracker()
        result = tracker.update([{"pid": -1, "name": "Bad"}, None, {"pid": 2, "name": ""}])
        self.assertEqual(result["active"], [])

    def test_game_process_snapshot_contract(self):
        with patch.object(services, "psutil", None):
            result = services.game_process_snapshot()
        self.assertFalse(result["available"])
        self.assertEqual(result["running_games"], [])

    def test_performance_report_exports_self_contained_html_and_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "performance.html"
            with patch.object(services, "hardware_snapshot") as hardware, patch.object(services, "gpu_snapshot", return_value={"available": False}), patch.object(services, "thermal_snapshot", return_value={"available": False}), patch.object(services, "game_process_snapshot", return_value={"available": True, "running_games": []}):
                hardware.return_value = services.HardwareSnapshot(platform="Windows", hostname="test", cpu_percent=1.0, logical_cpus=4, memory_percent=2.0, memory_used_gb=1.0, memory_total_gb=8.0, disk_percent=3.0, disk_used_gb=3.0, disk_total_gb=100.0, note="test")
                saved = services.export_performance_report(str(target), [], [], {"active": [], "completed": [{"name": "Test Game"}]})
            content = Path(saved).read_text(encoding="utf-8")
            self.assertIn("<!doctype html>", content)
            self.assertIn("schema_version", content)
            self.assertIn("game_sessions", content)
            self.assertIn("completed", content)
            self.assertNotIn("Test Game", content)

    def test_performance_report_exports_bounded_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "performance.json"
            with patch.object(services, "hardware_snapshot") as hardware, patch.object(services, "gpu_snapshot", return_value={"available": False}), patch.object(services, "thermal_snapshot", return_value={"available": False}), patch.object(services, "game_process_snapshot", return_value={"available": True, "running_games": []}):
                hardware.return_value = services.HardwareSnapshot(
                    platform="Windows", hostname="test", cpu_percent=10.0, logical_cpus=4,
                    memory_percent=20.0, memory_used_gb=2.0, memory_total_gb=8.0,
                    disk_percent=30.0, disk_used_gb=30.0, disk_total_gb=100.0, note="test"
                )
                saved = services.export_performance_report(
                    str(target), [[10, 20], ["bad", 2], [30, 40]], [[1, 2]]
                )
            payload = json.loads(Path(saved).read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], 1)
            self.assertEqual(len(payload["cpu_memory_samples"]), 2)
            self.assertEqual(payload["network_samples_kb_s"][0]["first"], 1.0)
            self.assertIn("privacy", payload)

    def test_network_snapshot_serializable(self):
        data=services.network_snapshot(); json.dumps(data); self.assertIn("hostname",data)
    def test_device_manager_workflow_requests_uac_elevation(self):
        with patch.object(services.os, "name", "nt"), patch.object(services, "_launch_elevated_device_manager", return_value=True) as launch:
            result = services.run_workflow_step("open_device_manager")
        self.assertEqual(result["status"], "started")
        launch.assert_called_once()

    def test_device_manager_uac_cancel_is_reported_not_raised(self):
        with patch.object(services.os, "name", "nt"), patch.object(services, "_launch_elevated_device_manager", return_value=False):
            result = services.run_workflow_step("open_device_manager")
        self.assertEqual(result["status"], "error")
        self.assertIn("UAC", result["detail"])

    def test_workflow_launch_failure_is_reported_not_raised(self):
        with patch.object(services.os, "name", "nt"), patch.object(services.subprocess, "Popen", side_effect=OSError("WinError 193")):
            result = services.run_workflow_step("open_task_manager")
        self.assertEqual(result["status"], "error")
        self.assertIn("无法启动", result["detail"])

    def test_system_report_redacts_local_identifiers(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "system.json"
            hardware = services.HardwareSnapshot(platform="Windows", hostname="PRIVATE-HOST",
                cpu_percent=1.0, logical_cpus=4, memory_percent=2.0, memory_used_gb=1.0,
                memory_total_gb=8.0, disk_percent=3.0, disk_used_gb=3.0, disk_total_gb=100.0, note="ok")
            network = {"hostname":"PRIVATE-HOST","addresses":[{"adapter":"PRIVATE-ADAPTER","address":"192.168.1.25"}],
                       "traffic":{"sent_bytes":10,"received_bytes":20}}
            with patch.object(services, "hardware_snapshot", return_value=hardware), patch.object(services, "network_snapshot", return_value=network), patch.object(services, "maintenance_recommendations", return_value=[]), patch.object(services, "security_snapshot", return_value={}), patch.object(services, "gpu_snapshot", return_value={}), patch.object(services, "disk_health_snapshot", return_value={}):
                services.export_system_report(str(target))
            payload = json.loads(target.read_text(encoding="utf-8"))
            serialized = json.dumps(payload)
            self.assertNotIn("PRIVATE-HOST", serialized)
            self.assertNotIn("PRIVATE-ADAPTER", serialized)
            self.assertNotIn("192.168.1.25", serialized)
            self.assertEqual(payload["network"]["traffic"]["sent_bytes"], 10)

    def test_performance_report_redacts_hostname_and_game_process_identifiers(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "performance.json"
            hardware = services.HardwareSnapshot(platform="Windows", hostname="PRIVATE-HOST",
                cpu_percent=1.0, logical_cpus=4, memory_percent=2.0, memory_used_gb=1.0,
                memory_total_gb=8.0, disk_percent=3.0, disk_used_gb=3.0, disk_total_gb=100.0, note="ok")
            with patch.object(services, "hardware_snapshot", return_value=hardware), patch.object(services, "gpu_snapshot", return_value={"available":False}), patch.object(services, "thermal_snapshot", return_value={"available":False}), patch.object(services, "game_process_snapshot", return_value={"available":True,"running_games":[{"pid":1234,"name":"PRIVATE-GAME"}]}):
                services.export_performance_report(str(target), [], [], {"active":[{"pid":1234,"name":"PRIVATE-GAME"}],"completed":[]})
            serialized = target.read_text(encoding="utf-8")
            self.assertNotIn("PRIVATE-HOST", serialized)
            self.assertNotIn("PRIVATE-GAME", serialized)
            self.assertNotIn("1234", serialized)

    def test_ping_rejects_option_injection_and_invalid_host(self):
        for host in ("-t","bad host","example.com;whoami","bad_host"):
            with self.subTest(host=host), self.assertRaises(ValueError): services.ping_host(host)
    def test_ping_clamps_count(self):
        with patch.object(services,"subprocess") as mocked:
            with patch.object(services.os,"name","nt"):
                mocked.run.return_value.stdout="ok"; mocked.run.return_value.stderr=""
                result=services.ping_host("example.com",999)
                self.assertEqual(result["host"],"example.com")
                self.assertEqual(mocked.run.call_args.args[0][2],"10")
    def test_workflow_allowlist_rejects_arbitrary_command(self):
        with self.assertRaises(ValueError): services.run_workflow_step("powershell Remove-Item")
    def test_plugin_manifest_is_data_only(self):
        with tempfile.TemporaryDirectory() as folder:
            manifest=Path(folder)/"demo"/"plugin.json"; manifest.parent.mkdir()
            manifest.write_text(json.dumps({"id":"demo","name":"Demo","version":"1.0","permissions":["read_system"]}),encoding="utf-8")
            result=services.discover_plugins(Path(folder))
            self.assertEqual(result[0]["id"],"demo"); self.assertIn("未加载代码",result[0]["status"])
            self.assertEqual(result[0]["permissions"],"read_system")

    def test_plugin_manifest_install_and_uninstall(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"source.json"
            source.write_text(json.dumps({"id":"demo","name":"Demo","version":"1.0"}),encoding="utf-8")
            with patch.object(services,"APP_DIR",Path(folder)/"app"):
                result=services.install_plugin_manifest(str(source))
                self.assertEqual(result["id"],"demo")
                self.assertEqual(services.discover_plugins()[0]["id"],"demo")
                services.uninstall_plugin_manifest("demo")
                self.assertEqual(services.discover_plugins(), [])
                with self.assertRaises(ValueError):
                    services.uninstall_plugin_manifest("../outside")

    def test_plugin_manifest_rejects_invalid_identifier(self):
        with self.assertRaises(ValueError):
            services._validate_plugin_manifest({"id":"../bad","name":"Bad","version":"1.0"})
    def test_workflow_validation_and_round_trip(self):
        self.assertEqual(services.validate_workflow_steps(["open_task_manager"]), ["open_task_manager"])
        with self.assertRaises(ValueError):
            services.validate_workflow_steps(["powershell Remove-Item"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "workflow.json"
            services.save_workflow(str(path), ["open_task_manager", "open_windows_update"])
            self.assertEqual(services.load_workflow(str(path)), ["open_task_manager", "open_windows_update"])

    def test_maintenance_returns_guidance(self):
        self.assertTrue(services.maintenance_recommendations())

    def test_workflow_run_history_round_trip_and_bounded_read(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "workflow-log.jsonl"
            with patch.object(services, "WORKFLOW_LOG_FILE", log):
                record = services.record_workflow_run(
                    ["open_task_manager"],
                    [{"status": "started", "detail": "open_task_manager"}]
                )
                self.assertEqual(record["status"], "success")
                raw_lines = log.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(raw_lines), 1)
                self.assertEqual(json.loads(raw_lines[0])["steps"], ["open_task_manager"])
                self.assertEqual(len(services.read_workflow_log(1)), 1)
                with log.open("a", encoding="utf-8") as stream:
                    stream.write("not-json\n")
                self.assertEqual(len(services.read_workflow_log(10)), 1)
                with self.assertRaises(ValueError):
                    services.record_workflow_run(["open_task_manager"], [])

    def test_maintenance_scan_is_preview_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "preview.txt").write_text("safe preview", encoding="utf-8")
            result = services.maintenance_scan()
            self.assertEqual(result["mode"], "preview-only")
            self.assertIn("未删除", result["note"])
            self.assertTrue((root / "preview.txt").exists())

    def test_signature_check_rejects_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileNotFoundError):
                services.verify_file_signature(str(Path(folder) / "missing.exe"))

    def test_plugin_install_rejects_oversized_or_invalid_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "bad.json"
            source.write_text(json.dumps({"id":"../escape","name":"Bad","version":"1"}), encoding="utf-8")
            with patch.object(services, "APP_DIR", Path(folder) / "app"):
                with self.assertRaises(ValueError):
                    services.install_plugin_manifest(str(source))
    def test_backup_and_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            settings=Path(folder)/"settings.json"; settings.write_text(json.dumps({"favorites":["taskmgr"]}),encoding="utf-8")
            archive_path=Path(folder)/"settings.zip"
            with patch.object(services,"SETTINGS_FILE",settings):
                services.backup_settings(str(archive_path)); settings.write_text("{}",encoding="utf-8")
                services.restore_settings(str(archive_path))
                self.assertEqual(json.loads(settings.read_text(encoding="utf-8")),{"favorites":["taskmgr"]})
    def test_restore_rejects_extra_archive_members(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "extra.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("settings.json", "{}")
                archive.writestr("BACKUP-INFO.json", json.dumps({"scope": "应用设置文件"}))
                archive.writestr("../outside.txt", "must not be extracted")
            with patch.object(services, "SETTINGS_FILE", Path(folder) / "settings.json"):
                with self.assertRaises(ValueError):
                    services.restore_settings(str(archive_path))
                self.assertFalse((Path(folder).parent / "outside.txt").exists())

    def test_restore_rejects_oversized_compressed_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "large.zip"
            archive_path.write_bytes(b"x" * (10 * 1024 * 1024 + 1))
            with self.assertRaises(ValueError):
                services.restore_settings(str(archive_path))

    def test_restore_rejects_untrusted_archive_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path=Path(folder)/"bad.zip"
            with zipfile.ZipFile(archive_path,"w") as archive:
                archive.writestr("settings.json","{}")
                archive.writestr("BACKUP-INFO.json",json.dumps({"scope":"arbitrary files"}))
            with patch.object(services,"SETTINGS_FILE",Path(folder)/"settings.json"):
                with self.assertRaises(ValueError): services.restore_settings(str(archive_path))
if __name__=="__main__": unittest.main()
