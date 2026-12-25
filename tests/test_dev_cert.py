"""Check dev-cert issuance, renewal and an authenticated HTTPS request."""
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

BUILD = Path(__file__).resolve().parents[1] / "build"
SUFFIX = ".exe" if sys.platform == "win32" else ""
MANAGER = BUILD / ("dev-cert" + SUFFIX)
CLIENT = BUILD / ("api-check" + SUFFIX)
OPENSSL = os.environ.get("CERT_WATCH_PKI", "openssl")


class DevelopmentCertificates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(dir=BUILD)
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        cls.ca = cls.folder / "dev ca"
        cls.issue("init", "--days", "90")
        cls.issue("server", "localhost", "--days", "7", "--dns", "api.example.test", "--ip", "192.0.2.10")
        cls.issue("client", "alice")

    @classmethod
    def issue(cls, *args, code=0, directory=None):
        result = subprocess.run([MANAGER, *args, "--dir", directory or cls.ca, "--json"],
                                cwd=cls.folder, capture_output=True, timeout=90)
        if result.returncode != code:
            raise AssertionError((args, result.returncode, (result.stdout + result.stderr).decode()))
        if code == 3:
            return None
        record = json.loads(result.stdout)
        if record["status"] != ("ok" if code == 0 else "error"):
            raise AssertionError(record)
        return record

    @classmethod
    def openssl(cls, *args, valid=True):
        result = subprocess.run([OPENSSL, *args], cwd=cls.ca, capture_output=True, timeout=15)
        if (result.returncode == 0) != valid:
            raise AssertionError((args, result.stdout, result.stderr))
        return result.stdout.decode()

    def test_purpose_and_names(self):
        for name, role in [("localhost", "server"), ("alice", "client")]:
            record = self.issue("verify", name)
            self.assertEqual(record["role"], role)
            fields = ssl._ssl._test_decode_cert(str(self.ca / f"{name}.pem"))
            expiry = datetime.fromtimestamp(ssl.cert_time_to_seconds(fields["notAfter"]), timezone.utc)
            self.assertEqual(record["expires_at"], expiry.strftime("%Y-%m-%dT%H:%M:%SZ"))
            if sys.platform == "linux":
                self.assertEqual((self.ca / f"{name}.key").stat().st_mode & 0o777, 0o600)
        if sys.platform == "linux":
            self.assertEqual(self.ca.stat().st_mode & 0o777, 0o700)
            self.assertEqual((self.ca / "ca.key").stat().st_mode & 0o777, 0o600)
        for host in ("localhost", "api.example.test"):
            self.openssl("verify", "-CAfile", "ca.pem", "-purpose", "sslserver",
                         "-verify_hostname", host, "localhost.pem")
        for ip in ("127.0.0.1", "192.0.2.10"):
            self.openssl("verify", "-CAfile", "ca.pem", "-verify_ip", ip, "localhost.pem")
        self.openssl("verify", "-CAfile", "ca.pem", "-purpose", "sslclient", "alice.pem")
        self.openssl("verify", "-CAfile", "ca.pem", "-purpose", "sslclient", "localhost.pem", valid=False)
        self.openssl("verify", "-CAfile", "ca.pem", "-purpose", "sslserver", "alice.pem", valid=False)
        self.assertIn("CA:TRUE, pathlen:0", self.openssl("x509", "-in", "ca.pem", "-noout", "-ext", "basicConstraints"))

    def test_renewal_preserves_identity(self):
        key = (self.ca / "localhost.key").read_bytes()
        old = ssl._ssl._test_decode_cert(str(self.ca / "localhost.pem"))
        self.issue("renew", "localhost", "--days", "60")
        new = ssl._ssl._test_decode_cert(str(self.ca / "localhost.pem"))
        self.assertNotEqual(old["serialNumber"], new["serialNumber"])
        self.assertGreater(ssl.cert_time_to_seconds(new["notAfter"]), ssl.cert_time_to_seconds(old["notAfter"]))
        self.assertEqual(old["subject"], new["subject"])
        self.assertEqual(old["subjectAltName"], new["subjectAltName"])
        self.assertEqual(key, (self.ca / "localhost.key").read_bytes())
        self.issue("verify", "localhost")
        self.issue("renew", "alice", "--days", "365")
        self.issue("verify", "alice")
        self.assertEqual(ssl._ssl._test_decode_cert(str(self.ca / "alice.pem"))["notAfter"],
                         ssl._ssl._test_decode_cert(str(self.ca / "ca.pem"))["notAfter"])
        self.assertEqual(list(self.ca.glob(".bhash-enc-*")), [])

    def test_refuse_collisions_and_invalid_inputs(self):
        original = {p.name: p.read_bytes() for p in self.ca.iterdir()}
        self.issue("init", code=2)
        self.issue("server", "localhost", code=2)
        self.issue("client", "alice", code=2)
        for args in [("server", "../other"), ("client", "ca"), ("client", "alice", "--dns", "bad.test"),
                     ("server", "invalid_name"), ("server", "host", "--ip", "999.0.0.1"),
                     ("server", "host", "--dns", "a.test,IP:127.0.0.1"), ("renew", "alice", "--days", "0"),
                     ("verify", "alice", "--days", "10"), ("client", "con")]:
            self.issue(*args, code=3)
        self.assertEqual(original, {p.name: p.read_bytes() for p in self.ca.iterdir()})

    def test_reject_wrong_key_and_tampering(self):
        work = self.folder / "damaged"
        work.mkdir()
        for name in ("ca.pem", "ca.key", "alice.pem", "alice.key"):
            (work / name).write_bytes((self.ca / name).read_bytes())
        original = (work / "alice.pem").read_bytes()
        (work / "alice.key").write_bytes((self.ca / "localhost.key").read_bytes())
        for command in ("verify", "renew"):
            self.issue(command, "alice", code=1, directory=work)
        self.assertEqual((work / "alice.pem").read_bytes(), original)
        (work / "alice.key").write_bytes((self.ca / "alice.key").read_bytes())
        der = bytearray(ssl.PEM_cert_to_DER_cert(original.decode()))
        der[-1] ^= 1
        modified = ssl.DER_cert_to_PEM_cert(der).encode()
        (work / "alice.pem").write_bytes(modified)
        self.issue("renew", "alice", code=1, directory=work)
        self.assertEqual((work / "alice.pem").read_bytes(), modified)
        (work / "ca.key").write_bytes((self.ca / "localhost.key").read_bytes())
        self.issue("client", "bob", code=2, directory=work)
        self.assertFalse((work / "bob.key").exists())

    def test_mutual_tls(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(self.ca / "localhost.pem", self.ca / "localhost.key")
        context.load_verify_locations(self.ca / "ca.pem")
        context.verify_mode = ssl.CERT_REQUIRED
        authenticated = []
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(15)
            endpoint = f"https://127.0.0.1:{listener.getsockname()[1]}/health"

            def serve():
                for _ in range(2):
                    try:
                        conn, _ = listener.accept()
                        with conn:
                            conn.settimeout(10)
                            with context.wrap_socket(conn, server_side=True) as tls:
                                authenticated.append(tls.getpeercert()["subject"])
                                if tls.recv(4096).startswith(b"GET /health HTTP/1.1"):
                                    tls.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nready")
                    except OSError:
                        # The request without a client certificate must fail.
                        continue

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            args = [CLIENT, endpoint, "--ca", "ca.pem", "--expect", "200", "--contains", "ready", "--json"]
            anonymous = subprocess.run(args, cwd=self.ca, capture_output=True, timeout=25)
            self.assertEqual(anonymous.returncode, 2, anonymous.stdout.decode())
            result = subprocess.run(args + ["--cert", "alice.pem", "--key", "alice.key"],
                                    cwd=self.ca, capture_output=True, timeout=25)
            thread.join(timeout=10)
            self.assertFalse(thread.is_alive())
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
            self.assertEqual(json.loads(result.stdout)["http_status"], 200)
            self.assertEqual(authenticated, [((("commonName", "alice"),),)])
            print("Mutual TLS verified: rejected anonymous request, accepted alice", flush=True)


if __name__ == "__main__":
    unittest.main()
