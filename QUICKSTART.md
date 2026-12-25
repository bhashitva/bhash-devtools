# Bhash Devtools

## शुरुआत · Getting started

Linux x86-64 पर `.tar.gz` फ़ाइल खोलें। Windows x86-64 पर ZIP फ़ाइल खोलें। निकाली गई निर्देशिका में टर्मिनल खोलें। पाँचों उपकरण सीधे चलते हैं।

Extract the Linux x86-64 tarball or Windows x86-64 ZIP. Open a terminal in the extracted directory. On Linux, `cert-watch` and `api-check` use the system's glibc.

**Linux**

```sh
./cert-watch --help
./release-sign --help
./api-check --help
./secure-share --help
./dev-cert --help
```

**Windows PowerShell**

```powershell
chcp 65001
.\cert-watch.exe --help
.\release-sign.exe --help
.\api-check.exe --help
.\secure-share.exe --help
.\dev-cert.exe --help
```

## वेबसाइट जाँचें · Check a website

`cert-watch` और `api-check` डिफ़ॉल्ट रूप से सिस्टम का DNS रिज़ॉल्वर इस्तेमाल करते हैं। अपना TCP DNS रिज़ॉल्वर चुनने के लिए `--dns IP:PORT` दें।

Both tools use the system resolver by default. Pass `--dns IP:PORT` to select a TCP DNS resolver.

```sh
./cert-watch bhashitva.org
./api-check https://bhashitva.org/
```

## स्थानीय उदाहरण · Local example

नई निर्देशिका में विकास के लिए CA और सर्वर प्रमाणपत्र बनाएँ। फिर प्रमाणपत्र की समाप्ति जाँचें। Windows पर `./dev-cert` की जगह `.\dev-cert.exe` और `./cert-watch` की जगह `.\cert-watch.exe` लिखें।

Create a development CA and server certificate in a new directory, then check the expiry. On Windows use `.\dev-cert.exe` and `.\cert-watch.exe` in the commands below.

```sh
./dev-cert init --dir dev-ca
./dev-cert server localhost --dir dev-ca
./cert-watch --file dev-ca/localhost.pem
```

निजी कुंजियाँ अपने पास रखें। Keep the unencrypted `.key` files private.

| Tool | उपयोग · Purpose |
| --- | --- |
| `cert-watch` | प्रमाणपत्र प्रहरी · Check certificate expiry and TLS identity |
| `release-sign` | रिलीज़ मुहर · Sign and verify release artifacts |
| `api-check` | एपीआई जाँच · Check HTTPS responses and mutual TLS |
| `secure-share` | सुरक्षित साझा · Encrypt and decrypt files with a passphrase |
| `dev-cert` | स्थानीय प्रमाणपत्र प्रबंधक · Issue, renew and verify development certificates |

[हिंदी निर्देश](https://github.com/bhashitva/bhash-devtools/blob/main/README.md) · [English guide](https://github.com/bhashitva/bhash-devtools/blob/main/README.en.md)
