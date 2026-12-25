"""Run HTTPS checks against a local TLS 1.3 server with controlled HTTP replies."""
import base64
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from tls_fixture import create_test_chain, tcp_dns

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "build" / ("api-check.exe" if sys.platform == "win32" else "api-check")


class ApiCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.folder = Path(directory.name)
        create_test_chain(cls.folder, os.environ.get("CERT_WATCH_PKI", "openssl"))
        cls.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.context.minimum_version = ssl.TLSVersion.TLSv1_3
        cls.context.set_alpn_protocols(["http/1.1"])
        cls.context.load_cert_chain(cls.folder / "server.pem", cls.folder / "server.key")

    def client(self, code, *args):
        result = subprocess.run([CLIENT, *args], cwd=self.folder, capture_output=True, timeout=25)
        self.assertEqual(result.returncode, code, result.stderr.decode() + repr(result.stdout[:300]))
        return result

    def exchange(self, code, reply, *args, path="/health?x=1", raw=False, delay=0, host="127.0.0.1"):
        received = []
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(10)
            port = listener.getsockname()[1]

            def serve():
                try:
                    conn, _ = listener.accept()
                    with conn:
                        conn.settimeout(10)
                        with self.context.wrap_socket(conn, server_side=True) as tls:
                            request = b""
                            while b"\r\n\r\n" not in request:
                                block = tls.recv(16384)
                                if not block:
                                    return
                                request += block
                            headers, body = request.split(b"\r\n\r\n", 1)
                            size = next((int(line.split(b":")[1]) for line in headers.split(b"\r\n")
                                         if line.lower().startswith(b"content-length:")), 0)
                            while len(body) < size:
                                block = tls.recv(16384)
                                if not block:
                                    return
                                body += block
                            received.append((headers, body, tls.selected_alpn_protocol()))
                            if delay:
                                time.sleep(delay)
                            for part in reply:
                                tls.sendall(part)
                            tls.unwrap().close()
                except OSError:
                    # A rejected handshake or client close can interrupt the server.
                    return

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            options = [] if raw else ["--json"]
            result = self.client(code, f"https://{host}:{port}{path}", "--ca", "ca.pem", *options, *args)
            thread.join(timeout=12)
            self.assertFalse(thread.is_alive())
        if raw:
            return result, received
        record = json.loads(result.stdout)
        self.assertGreaterEqual(record["elapsed_ms"], 0)
        if code < 2:
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0][2], "http/1.1")
            self.assertEqual(record["status"], "ok" if code == 0 else "failed")
            self.assertEqual(record["body_bytes"], len(base64.b64decode(record["body_base64"], validate=True)))
        else:
            self.assertEqual(record["status"], "error")
        return record, received

    def test_resolvers(self):
        reply = [b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"]
        _, received = self.exchange(0, reply, host="LOCALHOST")
        self.assertIn(b"Host: LOCALHOST:", received[0][0])
        with tcp_dns() as resolver:
            _, received = self.exchange(0, reply, "--dns", resolver, host="api.example.test")
        self.assertIn(b"Host: api.example.test:", received[0][0])

    def test_get_and_assertions(self):
        reply = [b"HTTP/1.1 200 OK\r\nContent-Length: 7\r", b"\n\r\nready", b"\x00\xff"]
        record, received = self.exchange(0, reply, "--contains", "ready", "--expect", "200")
        self.assertEqual(record["http_status"], 200)
        self.assertEqual(base64.b64decode(record["body_base64"]), b"ready\x00\xff")
        self.assertTrue(received[0][0].startswith(b"GET /health?x=1 HTTP/1.1\r\n"))
        self.assertEqual(received[0][1], b"")
        self.exchange(1, reply, "--contains", "missing")
        self.exchange(1, reply, "--expect", "201")
        self.exchange(0, [b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n"], "--expect", "404")

    def test_post_and_file(self):
        reply = [b"HTTP/1.1 201 Created\r\nContent-Length: 2\r\n\r\nOK"]
        result, received = self.exchange(0, reply, "--data", '{"id":1}', "--header", "Content-Type: application/json",
                                         "--header", "X-Test: value", "--name", "localhost", path="?new=1")
        headers, body, _ = received[0]
        self.assertTrue(headers.startswith(b"POST /?new=1 HTTP/1.1\r\nHost: localhost:"))
        self.assertIn(b"X-Test: value", headers)
        self.assertIn(b"Content-Type: application/json", headers)
        self.assertEqual(body, b'{"id":1}')
        data = bytes(range(256)) * 130
        (self.folder / "payload.bin").write_bytes(data)
        _, received = self.exchange(0, reply, "--method", "PUT", "--data-file", "payload.bin")
        self.assertEqual(received[0][1], data)
        self.assertTrue(received[0][0].startswith(b"PUT "))

    def test_chunked_and_head(self):
        chunks = [b"HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n",
                  b"3\r\nabc\r\n4;foo=1\r\nd", b"efg\r\n0\r\nX-Result: ok\r\n\r\n"]
        record, _ = self.exchange(0, chunks, "--contains", "cdef")
        self.assertEqual(base64.b64decode(record["body_base64"]), b"abcdefg")
        result, _ = self.exchange(0, [b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n"], "--method", "HEAD", raw=True)
        self.assertEqual(result.stdout, b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n")
        self.assertIn("जाँच सफल", result.stderr.decode())
        self.exchange(0, [b"HTTP/1.1 204 No Content\r\n\r\n"])
        record, _ = self.exchange(0, [b"HTTP/1.0 200 OK\r\n\r\nclosed"])
        self.assertEqual(base64.b64decode(record["body_base64"]), b"closed")

    def test_invalid_replies(self):
        prefix = b"HTTP/1.1 200 OK\r\n"
        for message in (b"Content-Length: 6\r\n\r\nshort", b"Content-Length: 1048577\r\n\r\n",
                        b"Content-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n",
                        b"Transfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n"):
            with self.subTest(message=message):
                self.exchange(2, [prefix + message])

    def test_tls_and_timeout(self):
        record, received = self.exchange(2, [], "--name", "bad.test")
        self.assertIn("मेल नहीं", record["message"])
        self.assertFalse(received)
        record, _ = self.exchange(2, [], "--timeout", "1", delay=1.4)
        self.assertIn("समय सीमा", record["message"])
        record = json.loads(self.client(2, "https://example.invalid/path", "--json").stdout)
        self.assertIn("DNS", record["message"])

    def test_usage(self):
        self.assertIn("एपीआई जाँच", self.client(0, "--help").stdout.decode())
        url = "https://localhost:8443/"
        for args in [("http://localhost",), ("https://user@localhost/",), ("https://localhost/#",),
                     (url, "--expect", "abc"), (url, "--timeout", "0"), (url, "--method", "TRACE"),
                     (url, "--header", "X-A: ok\r\nInjected: 1"), (url, "--header", "HOST: other"),
                     (url, "--header", "Content-Length: 20"), (url, "--data", "x", "--data-file", "a"),
                     (url, "--method", "GET", "--data", "x"), (url, "--header"),
                     (url, "--cert", "client.pem"), (url, "--key", "client.key")]:
            with self.subTest(args=args):
                self.client(3, *args)


if __name__ == "__main__":
    unittest.main()
