import hashlib
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

from lakehouse import serve
from lakehouse.source import save_json


class ReportContracts(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "reports/bundles/20261129T000000Z-abcdef"
        self.bundle.mkdir(parents=True)
        self.inventory = {}
        for name in ["run.json", "monthly.json", "stations.json"]:
            data = b"{}\n"
            (self.bundle / name).write_bytes(data)
            self.inventory[name] = hashlib.sha256(data).hexdigest()
        self.write_inventory()
        (self.root / "ui").mkdir()
        for name in ["index.html", "app.js", "style.css"]:
            (self.root / "ui" / name).write_text("test")
        self.patch = patch.object(serve, "ROOT", self.root)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temporary.cleanup()

    def write_inventory(self):
        save_json(self.bundle / "inventory.json", self.inventory)
        save_json(
            self.root / "reports/current.json",
            {
                "bundle": self.bundle.name,
                "inventory_sha256": hashlib.sha256(
                    (self.bundle / "inventory.json").read_bytes()
                ).hexdigest(),
            },
        )

    def test_valid_inventory_loads_same_verified_bytes(self):
        self.assertEqual(serve.load_bundle()["/api/run.json"], b"{}\n")

    def test_changed_asset_fails_closed(self):
        (self.bundle / "run.json").write_bytes(b'{"changed":true}')
        with self.assertRaisesRegex(ValueError, "content integrity"):
            serve.load_bundle()

    def test_changed_inventory_fails_closed(self):
        (self.bundle / "inventory.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "inventory integrity"):
            serve.load_bundle()

    def test_missing_required_report_rejected(self):
        del self.inventory["run.json"]
        self.write_inventory()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            serve.load_bundle()

    def test_inventory_traversal_rejected(self):
        self.inventory["../../outside.json"] = "00"
        self.write_inventory()
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            serve.load_bundle()

    def test_pointer_traversal_rejected(self):
        save_json(
            self.root / "reports/current.json",
            {"bundle": "../../outside", "inventory_sha256": "00"},
        )
        with self.assertRaisesRegex(ValueError, "bundle name"):
            serve.load_bundle()

    def test_http_serves_cached_verified_bytes_and_rejects_unknown_path(self):
        http = serve.server(0)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            (self.bundle / "run.json").write_bytes(b"changed after verified startup")
            with urllib.request.urlopen(
                f"http://127.0.0.1:{http.server_port}/api/run.json"
            ) as response:
                self.assertEqual(response.read(), b"{}\n")
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(f"http://127.0.0.1:{http.server_port}/data/manifest.json")
            self.assertEqual(error.exception.code, 404)
        finally:
            http.shutdown()
            http.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
