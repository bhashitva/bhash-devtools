"""Exercise the native release signer and cross-check its output with OpenSSL."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SIGNER = ROOT / "build" / ("release-sign.exe" if sys.platform == "win32" else "release-sign")
OPENSSL = os.environ.get("RELEASE_SIGN_OPENSSL", "openssl")


class ReleaseSignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.folder = Path(directory.name)
        cls.openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", "rsa.pem")
        cls.openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", "ec.pem")
        for key in ("rsa", "ec"):
            cls.openssl("pkey", "-in", f"{key}.pem", "-pubout", "-out", f"{key}.pub")
        print(cls.openssl("version").strip(), flush=True)

    @classmethod
    def openssl(cls, *args, valid=True):
        result = subprocess.run([OPENSSL, *args], cwd=cls.folder, capture_output=True, timeout=30)
        if (result.returncode == 0) != valid:
            raise AssertionError((args, result.stdout, result.stderr))
        return result.stdout.decode()

    def run_signer(self, expected, *args):
        result = subprocess.run([SIGNER, *args], cwd=self.folder, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, expected, (result.stdout + result.stderr).decode())
        return result.stdout.decode()

    def test_openssl_interoperability(self):
        # A binary release crossing two 32 KiB boundaries, with a partial final block.
        artifact = "release.zip"
        path = self.folder / artifact
        data = bytes(range(256)) * 257 + b"\x00\xff"
        for key, algorithm in (("rsa", "RSA-2048 PKCS#1 v1.5"), ("ec", "ECDSA P-256")):
            with self.subTest(algorithm=algorithm):
                path.write_bytes(data)
                signature = f"{key}.sig"
                signed = json.loads(self.run_signer(
                    0, "sign", "--key", f"{key}.pem", "--out", signature, artifact, "--json"))
                self.assertEqual((signed["status"], signed["algorithm"], signed["digest"]),
                                 ("signed", algorithm, "SHA-256"))
                verify = ("dgst", "-sha256", "-verify", f"{key}.pub", "-signature", signature, artifact)
                self.assertIn("Verified OK", self.openssl(*verify))
                print(f"OpenSSL verified {algorithm} / SHA-256", flush=True)
                args = ("verify", "--key", f"{key}.pub", "--signature", signature, artifact)
                self.assertEqual(json.loads(self.run_signer(0, *args, "--json"))["status"], "verified")

                path.write_bytes(data[:-1] + b"\xfe")
                self.openssl(*verify, valid=False)
                self.assertEqual(json.loads(self.run_signer(1, *args, "--json"))["status"], "invalid")
                path.write_bytes(data)
                self.openssl("dgst", "-sha256", "-sign", f"{key}.pem", "-out", f"{key}-openssl.sig", artifact)
                self.run_signer(0, "verify", "--key", f"{key}.pub", "--signature", f"{key}-openssl.sig", artifact)

    def test_der_keys_and_unicode_paths(self):
        self.openssl("pkey", "-in", "ec.pem", "-outform", "DER", "-out", "ec.der")
        self.openssl("pkey", "-in", "ec.pem", "-pubout", "-outform", "DER", "-out", "public.der")
        artifact = "रिलीज़ फ़ाइल.bin"
        (self.folder / artifact).write_bytes(b"")
        self.run_signer(0, "sign", "--key-format", "DER", "--key", "ec.der", "--out", "मुहर.sig", artifact)
        self.assertIn("हस्ताक्षर सही है", self.run_signer(
            0, "verify", "--key-format", "DER", "--key", "public.der", "--signature", "मुहर.sig", artifact))
        # Some Windows OpenSSL builds convert Unicode arguments to the ANSI code page.
        # Keep the exact files produced above and change only their names for OpenSSL.
        (self.folder / "मुहर.sig").rename(self.folder / "empty.sig")
        (self.folder / artifact).rename(self.folder / "empty.bin")
        self.assertIn("Verified OK", self.openssl(
            "dgst", "-sha256", "-verify", "ec.pub", "-signature", "empty.sig", "empty.bin"))

    def test_reject_invalid_signatures(self):
        (self.folder / "input").write_bytes(b"data")
        self.run_signer(0, "sign", "--key", "rsa.pem", "--out", "valid.sig", "input")
        signature = (self.folder / "valid.sig").read_bytes()
        self.assertEqual(len(signature), 256)
        self.run_signer(1, "verify", "--key", "ec.pub", "--signature", "valid.sig", "input")
        for broken in (b"", signature[:-1], bytes([signature[0] ^ 1]) + signature[1:]):
            (self.folder / "bad.sig").write_bytes(broken)
            self.run_signer(1, "verify", "--key", "rsa.pub", "--signature", "bad.sig", "input")

    def test_errors_preserve_outputs(self):
        (self.folder / "archive").write_bytes(b"original")
        (self.folder / "existing.sig").write_bytes(b"keep")
        self.run_signer(2, "sign", "--key", "rsa.pem", "--out", "existing.sig", "archive")
        self.assertEqual((self.folder / "existing.sig").read_bytes(), b"keep")
        for key, path in [("missing.pem", "archive"), ("ec.pub", "archive"), ("ec.pem", "absent")]:
            self.run_signer(2, "sign", "--key", key, "--out", "new.sig", path)
            self.assertFalse((self.folder / "new.sig").exists())
        self.run_signer(2, "verify", "--key", "rsa.pub", "--signature", "missing.sig", "archive")
        self.assertEqual((self.folder / "archive").read_bytes(), b"original")

    def test_usage(self):
        self.assertIn("रिलीज़ मुहर", self.run_signer(0, "--help"))
        for args in [("sign", "--key", "rsa.pem", "archive"),
                     ("verify", "--key", "rsa.pub", "--out", "out.sig", "archive"),
                     ("sign", "--key", "rsa.pem", "--key", "ec.pem", "--out", "out.sig", "archive"),
                     ("sign", "--key", "rsa.pem", "--out", "out.sig", "archive", "another"),
                     ("sign", "--key", "rsa.pem", "--key-format", "bad", "--out", "out.sig", "archive")]:
            self.run_signer(3, *args)
        self.assertFalse((self.folder / "out.sig").exists())


if __name__ == "__main__":
    unittest.main()
