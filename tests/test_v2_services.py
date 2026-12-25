import json, tempfile, unittest
from pathlib import Path
from wsc import services

class V2ServiceTests(unittest.TestCase):
    def test_hardware_snapshot_contract(self):
        item=services.hardware_snapshot()
        self.assertTrue(item.platform)
        self.assertTrue(item.hostname)
    def test_network_snapshot_serializable(self):
        data=services.network_snapshot()
        json.dumps(data)
        self.assertIn("hostname",data)
    def test_ping_rejects_shell_metacharacters(self):
        with self.assertRaises(ValueError):
            services.ping_host("example.com & whoami")
    def test_ping_rejects_empty_host(self):
        with self.assertRaises(ValueError):
            services.ping_host(" ")
    def test_workflow_allowlist(self):
        with self.assertRaises(ValueError):
            services.run_workflow_step("powershell Remove-Item")
    def test_plugin_manifest_is_data_only(self):
        with tempfile.TemporaryDirectory() as folder:
            manifest=Path(folder)/"demo"/"plugin.json"
            manifest.parent.mkdir()
            manifest.write_text(json.dumps({"id":"demo","name":"Demo","version":"1.0"}),encoding="utf-8")
            result=services.discover_plugins(Path(folder))
            self.assertEqual(result[0]["id"],"demo")
            self.assertIn("未加载代码",result[0]["status"])
    def test_maintenance_returns_guidance(self):
        self.assertTrue(services.maintenance_recommendations())

if __name__=="__main__":
    unittest.main()
