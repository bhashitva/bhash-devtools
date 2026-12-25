## Bhash Devtools @VERSION@

`cert-watch` और `api-check` अब P-384 जारीकर्ता के SHA-384 वाले ECDSA हस्ताक्षर सत्यापित करते हैं। इससे `bhashitva.org` जैसे सर्वर की प्रमाणपत्र शृंखला जाँची जा सकती है।

`cert-watch` and `api-check` now verify ECDSA certificate signatures from P-384 issuers using SHA-384, including the chain served by `bhashitva.org`.

Windows और Linux पर `cert-watch` और `api-check` अब डिफ़ॉल्ट रूप से सिस्टम का DNS रिज़ॉल्वर इस्तेमाल करते हैं। अपना TCP DNS रिज़ॉल्वर चुनने के लिए `--dns IP:PORT` दें।

`cert-watch bhashitva.org` and `api-check https://bhashitva.org/` now use the system resolver by default on Windows and Linux. Use `--dns IP:PORT` to select a specific TCP DNS resolver. The Linux builds of these two tools use glibc.

इस रिलीज़ में पाँचों उपकरण एक साथ मिलते हैं। अपने सिस्टम के लिए फ़ाइल डाउनलोड करें, उसे खोलें और निकाली गई निर्देशिका में `QUICKSTART.md` पढ़ें।

Download the archive for your system and open `QUICKSTART.md` in the extracted directory. Each archive includes all five native x86-64 tools. No build step is required.

- [Windows x86-64 · ZIP](https://github.com/bhashitva/bhash-devtools/releases/download/@VERSION@/bhash-devtools-@VERSION@-windows-x86_64.zip)
- [Linux x86-64 · tar.gz](https://github.com/bhashitva/bhash-devtools/releases/download/@VERSION@/bhash-devtools-@VERSION@-linux-x86_64.tar.gz)
- [SHA-256 checksums](https://github.com/bhashitva/bhash-devtools/releases/download/@VERSION@/SHA256SUMS)

| उपकरण | Command | What it does |
| --- | --- | --- |
| प्रमाणपत्र प्रहरी | `cert-watch` | Check local and live TLS certificates |
| रिलीज़ मुहर | `release-sign` | Sign and verify files with RSA-2048 or ECDSA P-256 |
| एपीआई जाँच | `api-check` | Check HTTPS status and response bodies, including mTLS |
| सुरक्षित साझा | `secure-share` | Encrypt and decrypt files with AES-256-GCM |
| स्थानीय प्रमाणपत्र प्रबंधक | `dev-cert` | Create a local CA and issue, renew and verify TLS identities |

Start with `./cert-watch --help` on Linux or `.\cert-watch.exe --help` in PowerShell. The tools use Hindi diagnostics and support JSON output for scripts.

**Windows note** · During local testing, `secure-share` sometimes reported that the destination already existed even though the expected file appeared. If this happens, check the output before retrying. The Windows and Linux CI exchange tests passed.

[हिंदी उपयोग निर्देश](https://github.com/bhashitva/bhash-devtools/blob/@VERSION@/README.md) · [English usage guide](https://github.com/bhashitva/bhash-devtools/blob/@VERSION@/README.en.md)
