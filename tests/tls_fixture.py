"""Create a short-lived CA and loopback server certificate for the HTTPS tests."""
import subprocess


def create_test_chain(folder, openssl):
    def pki(*args):
        subprocess.run([openssl, *args], cwd=folder, check=True, capture_output=True)

    pki("genrsa", "-out", "ca.key", "2048")
    pki("req", "-x509", "-new", "-key", "ca.key", "-sha256", "-days", "90",
        "-subj", "/CN=TestCA", "-out", "ca.pem")
    pki("genrsa", "-out", "server.key", "2048")
    pki("req", "-new", "-key", "server.key", "-subj", "/CN=localhost", "-out", "server.csr")
    (folder / "server.ext").write_bytes(
        b"basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
        b"extendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost,IP:127.0.0.1\n")
    pki("x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
        "-CAcreateserial", "-out", "server.pem", "-days", "12", "-sha256", "-extfile", "server.ext")
