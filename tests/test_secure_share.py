"""Exercise BhashOpenSSL GCM file exchange with disposable test passphrases."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from share_exchange import SHARE, PAYLOAD

ROOT = Path(__file__).resolve().parents[1]


class SecureShareTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=ROOT / "build")
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.password = self.folder / "पास वाक्य.txt"
        self.password.write_bytes(b"gcm-known-answer\r\nignored second line")
        # Independent AES-GCM known answer in the pinned BhashOpenSSL checkout.
        self.vector = base64.b64decode((ROOT / ".openssl/tests/enc_gcm.b64").read_bytes())
        (self.folder / "vector").write_bytes(self.vector)

    def run_share(self, code, *args):
        result = subprocess.run([SHARE, *args], cwd=self.folder, input=b"", capture_output=True, timeout=45)
        self.assertEqual(result.returncode, code, (result.stdout + result.stderr).decode())
        self.assertNotIn(b"gcm-known-answer", result.stdout + result.stderr)
        self.assertEqual(list(self.folder.glob(".bhash-enc-*")), [])
        return result

    def process(self, code, operation, source, target):
        result = self.run_share(code, operation, source, "--out", target, "--pass-file", self.password, "--json")
        record = json.loads(result.stdout)
        self.assertEqual(record["format"], "BHGCM001")
        self.assertEqual(record["status"], operation + "ed" if code == 0 else "error")
        return record

    def test_round_trip(self):
        # The long UTF-8 passphrase exercises BhashOpenSSL's HMAC key normalization.
        self.password.write_bytes(("साझा परीक्षण " * 4).encode() + b"\n")
        for index, data in enumerate((b"", PAYLOAD)):
            source = self.folder / "मूल फ़ाइल"
            source.write_bytes(data)
            encrypted = self.folder / f"साझा-{index}.bhgcm"
            plain = self.folder / f"प्राप्त-{index}"
            self.process(0, "encrypt", source, encrypted)
            blob = encrypted.read_bytes()
            self.assertEqual(blob[:8], b"BHGCM001")
            self.assertEqual(int.from_bytes(blob[8:12], "big"), 600000)
            self.assertEqual(len(blob), len(data) + 56)
            self.process(0, "decrypt", encrypted, plain)
            self.assertEqual(plain.read_bytes(), data)
            self.assertEqual(source.read_bytes(), data)
            if sys.platform == "linux":
                self.assertEqual(plain.stat().st_mode & 0o777, 0o600)
                self.assertEqual(encrypted.stat().st_mode & 0o777, 0o600)
            if data:
                # The tag fails after several blocks have been written to the temporary file.
                (self.folder / "changed").write_bytes(blob[:-1] + bytes([blob[-1] ^ 1]))
                self.process(1, "decrypt", "changed", "partial")
                self.assertFalse((self.folder / "partial").exists())

    def test_fresh_salt_and_nonce(self):
        (self.folder / "plain").write_bytes(b"identical payload")
        self.process(0, "encrypt", "plain", "first")
        self.process(0, "encrypt", "plain", "second")
        first = (self.folder / "first").read_bytes()
        second = (self.folder / "second").read_bytes()
        self.assertNotEqual(first[12:28], second[12:28])
        self.assertNotEqual(first[28:40], second[28:40])
        self.assertNotEqual(first[40:], second[40:])

    def test_known_answer(self):
        result = self.run_share(0, "decrypt", "vector", "--out", "plain", "--pass-file", self.password)
        self.assertIn("प्रामाणिकता", result.stdout.decode())
        self.assertEqual((self.folder / "plain").read_bytes(), b"Bhash AES-GCM known answer")

    def test_reject_changes_and_wrong_passphrase(self):
        for offset in (0, 11, 12, 28, 40, len(self.vector) - 1):
            modified = bytearray(self.vector)
            modified[offset] ^= 1
            (self.folder / "modified").write_bytes(modified)
            self.process(1, "decrypt", "modified", "plain")
            self.assertFalse((self.folder / "plain").exists())
        for data in (self.vector[:39], self.vector[:-1], self.vector + b"x",
                     self.vector[:8] + (1000001).to_bytes(4, "big") + self.vector[12:]):
            (self.folder / "modified").write_bytes(data)
            self.process(1, "decrypt", "modified", "plain")
            self.assertFalse((self.folder / "plain").exists())
        self.password.write_bytes(b"wrong password")
        self.process(1, "decrypt", "vector", "plain")
        self.assertFalse((self.folder / "plain").exists())

    def test_existing_destination(self):
        destination = self.folder / "existing"
        destination.write_bytes(b"keep these bytes")
        self.process(2, "decrypt", "vector", destination)
        self.assertEqual(destination.read_bytes(), b"keep these bytes")
        self.process(2, "encrypt", "vector", "vector")
        self.assertEqual((self.folder / "vector").read_bytes(), self.vector)
        self.process(2, "encrypt", "missing", "new")
        self.assertFalse((self.folder / "new").exists())

    def test_passphrase_errors(self):
        for invalid in (b"", b"\n", b"bad\x00key", b"x" * 1024):
            self.password.write_bytes(invalid)
            self.process(2, "encrypt", "vector", "new")
            self.assertFalse((self.folder / "new").exists())
        self.run_share(2, "encrypt", "vector", "--out", "new", "--pass-file", "missing")
        self.assertFalse((self.folder / "new").exists())

    def test_usage(self):
        self.assertIn("सुरक्षित साझा", self.run_share(0, "--help").stdout.decode())
        for args in (("encrypt", "vector"), ("decrypt", "--out", "new"),
                     ("encrypt", "vector", "--out", "new", "--out", "old"),
                     ("encrypt", "vector", "--out", "new", "--pass", "not-a-password"),
                     ("encrypt", "vector", "second", "--out", "new"),
                     ("decrypt", "vector", "--out", "new", "--pass-file")):
            self.run_share(3, *args)
        self.assertFalse((self.folder / "new").exists())


if __name__ == "__main__":
    unittest.main()
