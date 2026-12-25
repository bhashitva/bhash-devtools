# Bhash Devtools

[हिंदी](README.md)

Native Bhash command-line tools built with BhashOpenSSL. The executables run without a JVM, Python or an external OpenSSL installation.

## Download

Get the [latest Windows or Linux x86-64 archive](https://github.com/bhashitva/bhash-devtools/releases/latest). Extract it and open `QUICKSTART.md` for examples. Both archives contain all five executables. On Linux, `cert-watch` and `api-check` use glibc for system name resolution.

## Build from source

Use Linux or Windows x86-64 with Git, Python 3.9+ and JDK 17+. Install Clang 18 on Linux, or LLVM with Clang and LLD plus the Windows SDK on Windows.

```sh
git clone https://github.com/bhashitva/bhash-devtools.git
cd bhash-devtools
python build.py
./build/cert-watch --help
./build/release-sign --help
./build/api-check --help
./build/secure-share --help
./build/dev-cert --help
```

To build a single app, pass its name, for example `python build.py api-check`. On Windows use commands such as `.\build\api-check.exe --help`. For a UTF-8 console use `chcp 65001` first.

The build fetches a clean checkout of [BhashOpenSSL fd5bedf](https://github.com/bhashitva/bhash-openssl/tree/fd5bedf507dcc62a4ec9865934bf082f1b37baf1) into `.openssl/` and verifies the SHA-256 of the Bhash 0.34.0 compiler. Set `BHASH_COMPILER_JAR` to use a local copy. Set `CC` on Linux to override `clang-18`. Windows defaults to `C:\Program Files\LLVM\bin` and the newest installed Windows SDK. Override those paths with `BHASH_LLVM_BIN` and `BHASH_WINDOWS_SDK_UM_LIB`.

The scalar backend uses byte buffers. The build generates Bhash functions for the UTF-8 strings in each application's `messages.json`. The pin matters because the applications use BhashOpenSSL's internal certificate, TLS, digest and file-encryption routines.

## Certificate Watch · प्रमाणपत्र प्रहरी

Check X.509 files and TLS 1.3 endpoints in one batch. [watch.bhash](apps/cert-watch/watch.bhash) handles the CLI and batches, [certificate.bhash](apps/cert-watch/certificate.bhash) handles inspection and TLS, and [report.bhash](apps/cert-watch/report.bhash) formats the output.

Both `cert-watch` and `api-check` verify ECDSA certificates signed by P-384 issuers with SHA-384, including chains with a P-256 server key.

### Usage

```sh
./build/cert-watch --days 7 --file server.pem --file server.der
./build/cert-watch --ca ca.pem --name server.example.test 127.0.0.1:4433
./build/cert-watch bhashitva.org
./build/cert-watch --json --dns 192.0.2.53:53 example.com api.example.com:8443
```

- Supply one PEM or DER certificate per `--file`. File inspection checks the certificate structure and dates only. TLS checks verify the chain and SAN before reporting the leaf certificate.
- Use `HOST[:PORT]`, `IPv4[:PORT]` or `[IPv6]:PORT`. The default port is 443. Hostnames use the system resolver by default. To override it with a TCP DNS resolver, pass `--dns IP:PORT` and replace the example address with your resolver's address.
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

## API Check · एपीआई जाँच

Send one HTTP/1.1 request over verified TLS 1.3 and check the response in a script or release pipeline. The [shared Bhash TLS client](apps/shared/tls.bhash) verifies the server certificate chain and identity before sending HTTP data.

```sh
./build/api-check https://localhost:8443/health --ca ca.pem --expect 200 --contains ready
./build/api-check https://localhost:8443/items --ca ca.pem --header "Content-Type: application/json" --data-file item.json --expect 201 --json
./build/api-check https://127.0.0.1:8443/health --ca ca.pem --name api.example.test
```

- Use an HTTPS URL with an ASCII, percent-encoded path and optional query. The default port is 443. Hostnames use the system resolver by default. Pass `--dns IP:PORT` to use a specific TCP DNS resolver. Use `--ca FILE` for a PEM trust bundle or the BhashOpenSSL default trust store. `--name HOST` sets the expected DNS name, SNI and HTTP Host for a connection to a specific address.
- The default method is GET. `--data TEXT` or `--data-file FILE` selects POST unless you specify `--method`. Supported methods are GET, HEAD, POST, PUT, PATCH and DELETE. Repeat `--header "Name: value"` for extra headers. The client manages Host and framing headers.
- For mutual TLS, supply both `--cert FILE` and `--key FILE` with a PEM client certificate and its matching unencrypted private key.
- The default success condition is any 2xx status. `--expect CODE` sets one expected status from 200 to 599. `--contains TEXT` adds a case-sensitive byte match on the response body. Redirects are returned as received.
- The TCP, TLS and HTTP exchange has a shared 15-second deadline. Set `--timeout SECONDS` from 1 to 300. Name resolution runs first and uses the system resolver's own timing or a separate 15-second deadline with `--dns`. Request and decoded response bodies are limited to 1 MiB each. The client handles Content-Length, chunked transfer and bodies terminated by TLS close_notify.

By default stdout contains the HTTP status line, response headers and body with any chunk framing removed. Stderr carries the Hindi diagnostic. For machine-readable output, `--json` emits one object with `status`, `elapsed_ms` and `message`. Completed responses also include `http_status`, `body_bytes` and `body_base64` for binary-safe inspection.

| Exit | Meaning |
| --- | --- |
| 0 | `ok` or help displayed |
| 1 | `failed` status or body assertion |
| 2 | `error` during file access, connection, TLS, timeout or HTTP parsing |
| 3 | Invalid URL or arguments |

Run `python tests/test_api_check.py` for the loopback HTTPS tests. They use the same OpenSSL fixture generator as Certificate Watch. See [request construction](apps/api-check/request.bhash), [response parsing](apps/api-check/response.bhash) and [checks and reporting](apps/api-check/api.bhash).

## Secure Share · सुरक्षित साझा

Use `python build.py secure-share` to build just this tool. The sender and recipient can use either Linux or Windows. For example, the sender can encrypt a ZIP file on Linux.

```sh
./build/secure-share encrypt report.zip --out report.bhgcm
```

Enter the passphrase twice at the hidden prompt. Send `report.bhgcm` and share the passphrase through a separate channel. The recipient can decrypt the file on Windows by entering the same passphrase once.

```powershell
.\build\secure-share.exe decrypt report.bhgcm --out received.zip
```

Both commands require a new destination. The app writes a private temporary file in the destination directory and publishes it under the requested name only after the operation succeeds. Decryption checks the authentication tag before publication. A wrong passphrase or a modified file leaves the destination absent. Existing files are preserved.

For automation, use `--pass-file FILE` with a private file containing the passphrase on its first line. It accepts 1–1023 bytes and strips a trailing line ending. The CLI accepts passphrases through the terminal or a file.

```sh
./build/secure-share encrypt report.zip --out report.bhgcm --pass-file private.txt --json
```

The [BhashOpenSSL BHGCM001 format](https://github.com/bhashitva/bhash-openssl/blob/fd5bedf507dcc62a4ec9865934bf082f1b37baf1/README.md#encrypting-files) uses AES-256-GCM and PBKDF2-HMAC-SHA256. Each encryption uses 600,000 iterations, a fresh 16-byte salt and a fresh 12-byte nonce. The 40-byte authenticated header and 16-byte tag add 56 bytes to the input size. The [Bhash implementation](apps/secure-share/share.bhash) streams the input in 16 KiB blocks.

`--json` returns a single UTF-8 object containing `status` (`encrypted`, `decrypted` or `error`), `format` and a Hindi `message`. Invalid arguments produce a usage diagnostic on stderr.

| Exit | Meaning |
| --- | --- |
| 0 | File published or help displayed |
| 1 | Decryption failed. Check the passphrase, file format and integrity. |
| 2 | Passphrase input, confirmation, file access, encryption or publication failed |
| 3 | Invalid arguments |

Run `python tests/test_secure_share.py` after building. The suite covers round trips, a known-answer fixture, tampering, wrong passphrases and existing destinations. CI also encrypts a public test payload on each operating system and compares the decrypted bytes on the other.

## Development Certificate Manager · स्थानीय प्रमाणपत्र प्रबंधक

`dev-cert` creates a private development CA and issues separate TLS server and client identities. Use `python build.py dev-cert` to build the manager alone. The examples below use the ignored `build/` directory for local keys.

```sh
./build/dev-cert init --dir build/dev-ca
./build/dev-cert server localhost --dir build/dev-ca --dns api.example.test
./build/dev-cert client alice --dir build/dev-ca
./build/dev-cert verify localhost --dir build/dev-ca --json
./build/dev-cert renew localhost --dir build/dev-ca --days 60
```

- `init` requires a new directory and creates `ca.pem` and `ca.key`. The CA has a path length of zero. Trust `ca.pem` explicitly in local development tools. Keep the unencrypted PEM private keys in the private directory. The manager leaves the system trust store unchanged.
- Each identity gets a new RSA-2048 key in `NAME.key` and a SHA-256-signed certificate in `NAME.pem`. Issuance refuses to overwrite either file. Use 1–64 lowercase ASCII letters, digits, dots, hyphens or underscores. The server name must be a valid DNS name. `localhost` also gets the IPv4 SAN `127.0.0.1`. Repeat `--dns NAME` or `--ip IPv4` for up to 16 additional names or addresses.
- The default validity is 3,650 days for the CA and 30 days for a leaf. Set `--days` from 1 to 3650. Leaf validity ends no later than the CA's expiry.
- `verify` checks validity, role, subject, issuer signature and key matching. `renew` accepts an expired leaf under a still-valid CA. It checks the old certificate and key, preserves the role, key and SANs, and replaces the certificate with a fresh serial number. Reload the service after renewal.

### Try mutual TLS

Start an OpenSSL test server on loopback. The uppercase `-Verify` option requires a client certificate.

```sh
openssl s_server -accept 127.0.0.1:8443 -tls1_3 -www -Verify 1 -verify_return_error -CAfile build/dev-ca/ca.pem -cert build/dev-ca/localhost.pem -key build/dev-ca/localhost.key
```

In a second terminal, send an authenticated request as `alice`.

```sh
./build/api-check https://localhost:8443/ --ca build/dev-ca/ca.pem --cert build/dev-ca/alice.pem --key build/dev-ca/alice.key --expect 200
```

The manager's `--json` output includes `status`, a Hindi `message` and, on success, `role` and `expires_at` in UTC. Exit codes are 0 for success, 1 for an invalid identity, 2 for CA or operational errors, and 3 for invalid arguments.

Run `python tests/test_dev_cert.py` after building all apps. The tests use OpenSSL to check the certificate purposes and names. They also require a client certificate on a loopback HTTPS server and check that `api-check` can authenticate with the issued key pair. [Bhash source](apps/dev-cert/)
