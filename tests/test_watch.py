"""Run with Python 3.9+ and the OpenSSL CLI on PATH."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest

from tls_fixture import create_test_chain, tcp_dns

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / "build" / ("cert-watch.exe" if sys.platform == "win32" else "cert-watch")
PKI = os.environ.get("CERT_WATCH_PKI", "openssl")


class WatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.folder = Path(directory.name)

        create_test_chain(cls.folder, PKI)
        pem = (cls.folder / "server.pem").read_text()
        (cls.folder / "server.der").write_bytes(ssl.PEM_cert_to_DER_cert(pem))

    def watch(self, code, *args):
        result = subprocess.run([WATCH, *args], cwd=self.folder, capture_output=True, timeout=25)
        self.assertEqual(result.returncode, code, (result.stdout + result.stderr).decode())
        return result.stdout.decode()

    def rows(self, code, *args):
        return [json.loads(line) for line in self.watch(code, "--json", *args).splitlines()]

    def test_help_and_usage(self):
        self.assertIn("प्रमाणपत्र प्रहरी", self.watch(0, "--help"))
        for args in [("--days", "-1", "localhost"), ("--file",), ("--json",),
                     ("--days", "abc", "localhost"), ("--bad", "localhost")]:
            self.assertEqual(self.watch(3, *args), "")

    def test_formats_and_threshold(self):
        path = "प्रमाण पत्र.pem"
        (self.folder / path).write_bytes((self.folder / "server.pem").read_bytes())
        rows = self.rows(1, "--file", path, "--file", "server.der")
        self.assertEqual([r["target"] for r in rows], [path, "server.der"])
        expiry = datetime.fromtimestamp(ssl.cert_time_to_seconds(
            ssl._ssl._test_decode_cert(str(self.folder / path))["notAfter"]), timezone.utc)
        for row in rows:
            self.assertEqual(row["issuer"], "CN=TestIssuer")
            self.assertEqual(row["expires_at"], expiry.strftime("%Y-%m-%dT%H:%M:%SZ"))
            self.assertEqual(row["days_remaining"], 12)
            self.assertEqual(row["status"], "warning")
        self.assertEqual(self.rows(0, "--days", "7", "--file", path)[0]["status"], "ok")
        self.assertIn("चेतावनी", self.watch(1, "--file", path))

    def test_failures_continue(self):
        (self.folder / "broken.pem").write_text("broken")
        rows = self.rows(2, "--file", "broken.pem", "--file", 'missing"file', "--file", "server.der")
        self.assertEqual([r["status"] for r in rows], ["error", "error", "warning"])
        self.assertEqual(rows[1]["target"], 'missing"file')
        self.assertIn("DNS", self.watch(2, "example.invalid"))

    def test_validity(self):
        # Inspect the dates of a local DER file independently of its signature.
        der = (self.folder / "server.der").read_bytes()
        dates = [i for i in range(len(der)) if der[i:i+2] == b"\x17\r" and der[i+14:i+15] == b"Z"]
        self.assertEqual(len(dates), 2)
        for year, status in [(2001, "expired"), (2040, "not_yet_valid")]:
            changed = bytearray(der)
            for i, value in zip(dates, (year, year + 1)):
                changed[i+2:i+4] = str(value)[-2:].encode()
            (self.folder / "dates.der").write_bytes(changed)
            self.assertEqual(self.rows(2, "--file", "dates.der")[0]["status"], status)

    def test_tls(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(self.folder / "chain.pem", self.folder / "server.key")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(25)
            port = listener.getsockname()[1]
            endpoint = f"127.0.0.1:{port}"
            names = []
            context.set_servername_callback(lambda tls, name, ctx: names.append(name))

            def serve():
                for _ in range(5):
                    try:
                        connection, _ = listener.accept()
                    except OSError:
                        return
                    with connection:
                        connection.settimeout(10)
                        try:
                            with context.wrap_socket(connection, server_side=True):
                                pass
                        except OSError:
                            pass  # Clients intentionally reject two connections.

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            row = self.rows(0, "--days", "7", "--ca", "ca.pem", endpoint)[0]
            self.assertEqual((row["type"], row["status"], row["issuer"]), ("tls", "ok", "CN=TestIssuer"))
            self.assertIn("मेल नहीं", self.watch(2, "--ca", "ca.pem", "--name", "bad.test", endpoint))
            self.assertIn("TLS", self.watch(2, "--ca", "server.pem", endpoint))
            self.rows(0, "--days", "7", "--ca", "ca.pem", f"LOCALHOST:{port}")
            with tcp_dns() as resolver:
                self.rows(0, "--days", "7", "--ca", "ca.pem", "--dns", resolver, f"api.example.test:{port}")
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(names[-2:], ["LOCALHOST", "api.example.test"])


if __name__ == "__main__":
    unittest.main()
