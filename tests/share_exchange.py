"""Cross-platform CI fixture. The password and payload are public test data."""
from pathlib import Path
import subprocess
import sys
import tempfile

BUILD = Path(__file__).resolve().parents[1] / "build"
SHARE = BUILD / ("secure-share.exe" if sys.platform == "win32" else "secure-share")
PAYLOAD = bytes(range(256)) * 257 + "सुरक्षित साझा".encode()
PASSPHRASE = "public-fixture-only: साझा 2026".encode()


def exchange(action):
    encrypted = BUILD / "exchange.bhgcm"
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        key = Path(folder) / "passphrase"
        key.write_bytes(PASSPHRASE + (b"\r\n" if sys.platform == "win32" else b"\n"))
        plain = Path(folder) / "मूल फ़ाइल.bin"
        if action == "create":
            plain.write_bytes(PAYLOAD)
            subprocess.run([SHARE, "encrypt", plain, "--out", encrypted, "--pass-file", key], check=True)
        else:
            subprocess.run([SHARE, "decrypt", encrypted, "--out", plain, "--pass-file", key], check=True)
            if plain.read_bytes() != PAYLOAD:
                raise SystemExit("Decrypted file differs from the original bytes")
            print(f"Verified all {len(PAYLOAD)} bytes on {sys.platform}")


if __name__ == "__main__":
    if sys.argv[1:] not in (["create"], ["verify"]):
        raise SystemExit("Expected create or verify")
    exchange(sys.argv[1])
