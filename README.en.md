# Bhash Devtools

[हिंदी](README.md)

Native Bhash command-line tools built with BhashOpenSSL. The executables run without a JVM, Python or an external OpenSSL installation.

## Build

Use Linux or Windows x86-64 with Git, Python 3.9+ and JDK 17+. Install Clang 18 on Linux, or LLVM with Clang and LLD plus the Windows SDK on Windows.

```sh
git clone https://github.com/bhashitva/bhash-devtools.git
cd bhash-devtools
python build.py
./build/cert-watch --help
./build/release-sign --help
```

To build a single app, run `python build.py cert-watch` or `python build.py release-sign`. On Windows run `.\build\cert-watch.exe --help` and `.\build\release-sign.exe --help`. For a UTF-8 console use `chcp 65001` first.

The build fetches a clean checkout of [BhashOpenSSL d8b0f87](https://github.com/bhashitva/bhash-openssl/tree/d8b0f87df239db8289e7a16616e0f5e11b34ae51) into `.openssl/` and verifies the SHA-256 of the Bhash 0.34.0 compiler. Set `BHASH_COMPILER_JAR` to use a local copy. Set `CC` on Linux to override `clang-18`. Windows defaults to `C:\Program Files\LLVM\bin` and the newest installed Windows SDK. Override those paths with `BHASH_LLVM_BIN` and `BHASH_WINDOWS_SDK_UM_LIB`.

The scalar backend uses byte buffers. The build generates Bhash functions for the UTF-8 strings in each application's `messages.json`. The pin matters because the applications use BhashOpenSSL's internal certificate, TLS and digest layouts.

## Certificate Watch · प्रमाणपत्र प्रहरी

Check X.509 files and TLS 1.3 endpoints in one batch. [watch.bhash](apps/cert-watch/watch.bhash) handles the CLI and batches, [certificate.bhash](apps/cert-watch/certificate.bhash) handles inspection and TLS, and [report.bhash](apps/cert-watch/report.bhash) formats the output.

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

## Release Sign · रिलीज़ मुहर

[release-sign](apps/release-sign/sign.bhash) signs the exact bytes of one artifact and writes a detached binary signature. BhashOpenSSL streams the file in 32 KiB chunks and selects the signature algorithm from the key.

| Key | Signature format |
| --- | --- |
| RSA-2048 | 256-byte RSA PKCS#1 v1.5 signature with SHA-256 |
| EC P-256 | DER-encoded ECDSA signature with SHA-256 |

### Sign and verify

Run the example in a fresh test directory containing `release.zip`, with the executable on your PATH. Keep the private key with the signer. Obtain the publisher's public key through a trusted channel before verifying a release.

```sh
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out private.pem
openssl pkey -in private.pem -pubout -out public.pem
release-sign sign --key private.pem --out release.zip.sig release.zip
release-sign verify --key public.pem --signature release.zip.sig release.zip
openssl dgst -sha256 -verify public.pem -signature release.zip.sig release.zip
```

OpenSSL prints `Verified OK` for the original file. For RSA, use `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out private.pem` in the first step.

Use an unencrypted private key for signing and a public key for verification. The default key format is PEM. Add `--key-format DER` for a DER key. The signature format is independent of the key encoding. The signer creates a new output file exclusively and refuses to overwrite an existing path.

### Automation and tests

Add `--json` to either command for a single UTF-8 JSON object with `status` and a Hindi `message`. Once the key is loaded, the object also includes `algorithm` and `digest`.

| Exit | Meaning |
| --- | --- |
| 0 | `signed`, `verified` or help displayed |
| 1 | `invalid` signature |
| 2 | `error` reading a key or file, signing or writing the output |
| 3 | Invalid arguments, with usage diagnostics on stderr |

Run `python tests/test_release_sign.py` to generate temporary keys, verify both algorithms with OpenSSL, check the reverse direction and reject a one-byte change. Set `RELEASE_SIGN_OPENSSL` to the OpenSSL executable path if it is outside your PATH.
