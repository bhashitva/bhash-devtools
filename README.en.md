# Bhash Devtools

[हिंदी](README.md)

## Certificate Watch · प्रमाणपत्र प्रहरी

A native Bhash CLI for checking X.509 files and TLS 1.3 endpoints in one batch. It uses BhashOpenSSL's Bhash source for decoding, trust, identity verification and network I/O. The executable runs without a JVM, Python or an external OpenSSL installation.

### Build

Use Linux or Windows x86-64 with Git, Python 3.9+ and JDK 17+. Install Clang 18 on Linux, or LLVM with Clang and LLD plus the Windows SDK on Windows.

```sh
git clone https://github.com/bhashitva/bhash-devtools.git
cd bhash-devtools
python build.py
./build/cert-watch --help
```

On Windows run `.\build\cert-watch.exe --help`. For a UTF-8 console use `chcp 65001` before running it.

The build fetches a clean checkout of [BhashOpenSSL d8b0f87](https://github.com/bhashitva/bhash-openssl/tree/d8b0f87df239db8289e7a16616e0f5e11b34ae51) into `.openssl/` and verifies the SHA-256 of the Bhash 0.34.0 compiler. Set `BHASH_COMPILER_JAR` to use a local copy. Set `CC` on Linux to override `clang-18`. Windows defaults to `C:\Program Files\LLVM\bin` and the newest installed Windows SDK. Override those paths with `BHASH_LLVM_BIN` and `BHASH_WINDOWS_SDK_UM_LIB`.

The scalar backend uses byte buffers. The build generates Bhash functions for the UTF-8 strings in [messages.json](apps/cert-watch/messages.json). [watch.bhash](apps/cert-watch/watch.bhash) handles the CLI and batches, [certificate.bhash](apps/cert-watch/certificate.bhash) handles inspection and TLS, and [report.bhash](apps/cert-watch/report.bhash) formats the output. The pin matters because the application uses BhashOpenSSL's internal certificate and TLS layouts.

### Usage

```sh
./build/cert-watch --days 7 --file server.pem --file server.der
./build/cert-watch --ca ca.pem --name server.example.test 127.0.0.1:4433
./build/cert-watch --json --dns 192.0.2.53:53 example.com api.example.com:8443
```

- Supply one PEM or DER certificate per `--file`. File inspection checks the certificate structure and dates only. TLS checks verify the chain and SAN before reporting the leaf certificate.
- Use `HOST[:PORT]`, `IPv4[:PORT]` or `[IPv6]:PORT`. The default port is 443. For DNS names other than `localhost`, replace the example resolver with a reachable TCP DNS resolver using `--dns IP:PORT`.
- `--ca` selects a PEM CA bundle. Otherwise the BhashOpenSSL default trust store applies. `--name` overrides both SNI and the expected DNS identity for every endpoint. Options apply to the entire batch.
- The default warning window is 30 days. `--days N` accepts 0 through 99999999. A certificate expiring within N × 24 hours, including the exact boundary, triggers a warning. Remaining days round up. Zero disables advance warnings.

### Automation

`--json` writes one UTF-8 object per target in input order. A successful inspection includes the RFC 2253 issuer, UTC expiry instant and remaining days.

```json
{"target":"server.pem","type":"file","status":"warning","issuer":"CN=TestCA","expires_at":"2027-01-06T12:00:00Z","days_remaining":12}
```

A failed check has `status: "error"` and a Hindi `message`. The process returns the highest exit code across the batch.

| Exit | Meaning |
| --- | --- |
| 0 | All targets `ok`, or help displayed |
| 1 | At least one `warning` |
| 2 | `expired`, `not_yet_valid` or `error` |
| 3 | Invalid arguments, with usage diagnostics on stderr |

### Tests

Run `python tests/test_watch.py` after building. The tests use the `openssl` CLI to generate temporary fixtures and Python's TLS server on loopback. Set `CERT_WATCH_PKI` to the absolute path to the OpenSSL executable if it is outside your PATH.
