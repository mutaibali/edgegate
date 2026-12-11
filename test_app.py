from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from harness import LocalApp


class EdgeGateTest(unittest.TestCase):
    def test_auth_quota_rotation_and_reset(self):
        with LocalApp() as app, patch("core.time.time", return_value=1200) as clock:
            req = {"action":"request","tenant":"sandbox","key":"incorrect"}
            self.assertEqual(app.request(req)[0], 401)
            req["key"] = "sandbox-demo"
            with ThreadPoolExecutor(8) as clients:
                statuses = list(clients.map(lambda _: app.request(req)[0], range(8)))
            self.assertEqual(sorted(statuses), [200]*4 + [429]*4)
            clock.return_value += 60
            self.assertEqual(app.request(req)[1]["upstream"]["items"][0], "gpu-small")
            self.assertEqual(app.request({"action":"policy","tenant":"sandbox",
                                          "key":"replacement","route":"health","quota":10})[0], 200)
            self.assertEqual(app.request(req)[0], 401)
            req["key"] = "replacement"
            self.assertEqual(app.request(req)[1]["upstream"], {"status":"ok"})

    def test_dashboard(self):
        with LocalApp() as app:
            self.assertIn(b"EdgeGate", app.request(path="/")[1])
            self.assertEqual(dict(app.request()[1]["metrics"])["Tenants"], 3)
