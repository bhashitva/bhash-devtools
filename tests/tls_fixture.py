"""Create a short-lived CA and loopback server certificate for the HTTPS tests."""
from contextlib import contextmanager
import socket
import subprocess
import threading


@contextmanager
def tcp_dns():
    """Answer one TCP A query for api.example.test with the TLS server's address."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(10)
        questions = []

        def serve():
            conn, _ = listener.accept()
            with conn, conn.makefile("rb") as stream:
                conn.settimeout(10)
                request = stream.read(int.from_bytes(stream.read(2), "big"))
                questions.append(request[12:])
                response = (request[:2] + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00"
                            + request[12:] + b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x1e"
                            + b"\x00\x04\x7f\x00\x00\x01")
                conn.sendall(len(response).to_bytes(2, "big") + response)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        yield f"127.0.0.1:{listener.getsockname()[1]}"
        thread.join(timeout=10)
        if questions != [b"\x03api\x07example\x04test\x00\x00\x01\x00\x01"]:
            raise AssertionError(f"Unexpected TCP DNS queries: {questions!r}")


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
        b"extendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost,DNS:api.example.test,IP:127.0.0.1\n")
    pki("x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
        "-CAcreateserial", "-out", "server.pem", "-days", "12", "-sha256", "-extfile", "server.ext")
