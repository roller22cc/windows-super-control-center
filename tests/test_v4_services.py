"""V4 service tests for data contracts, input validation and safe restore."""
import json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from wsc import services

class V4ServiceTests(unittest.TestCase):
    def test_hardware_snapshot_contract(self):
        item=services.hardware_snapshot()
        self.assertTrue(item.platform); self.assertTrue(item.hostname)
    def test_network_snapshot_serializable(self):
        data=services.network_snapshot(); json.dumps(data); self.assertIn("hostname",data)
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
    def test_backup_and_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            settings=Path(folder)/"settings.json"; settings.write_text(json.dumps({"favorites":["taskmgr"]}),encoding="utf-8")
            archive_path=Path(folder)/"settings.zip"
            with patch.object(services,"SETTINGS_FILE",settings):
                services.backup_settings(str(archive_path)); settings.write_text("{}",encoding="utf-8")
                services.restore_settings(str(archive_path))
                self.assertEqual(json.loads(settings.read_text(encoding="utf-8")),{"favorites":["taskmgr"]})
    def test_restore_rejects_untrusted_archive_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path=Path(folder)/"bad.zip"
            with zipfile.ZipFile(archive_path,"w") as archive:
                archive.writestr("settings.json","{}")
                archive.writestr("BACKUP-INFO.json",json.dumps({"scope":"arbitrary files"}))
            with patch.object(services,"SETTINGS_FILE",Path(folder)/"settings.json"):
                with self.assertRaises(ValueError): services.restore_settings(str(archive_path))
if __name__=="__main__": unittest.main()
