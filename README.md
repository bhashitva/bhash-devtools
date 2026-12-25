# Bhash Devtools

[English](README.en.md)

पाँचों उपकरण Bhash में लिखे हैं और BhashOpenSSL का उपयोग करते हैं।

- [प्रमाणपत्र प्रहरी](#प्रमाणपत्र-प्रहरी) से प्रमाणपत्रों की समाप्ति जाँचें।
- [रिलीज़ मुहर](#रिलीज़-मुहर) से रिलीज़ फ़ाइल पर हस्ताक्षर करें और उन्हें सत्यापित करें।
- [एपीआई जाँच](#एपीआई-जाँच) से HTTPS अनुरोध भेजें और उत्तर की जाँच करें।
- [सुरक्षित साझा](#सुरक्षित-साझा) से पासवाक्य के साथ फ़ाइल एन्क्रिप्ट करें और खोलें।
- [स्थानीय प्रमाणपत्र प्रबंधक](#स्थानीय-प्रमाणपत्र-प्रबंधक) से विकास के लिए TLS प्रमाणपत्र जारी करें और उनका नवीकरण करें।

## सीधे चलाएँ

[Windows और Linux के लिए तैयार फ़ाइलें डाउनलोड करें](https://github.com/bhashitva/bhash-devtools/releases/latest)। अपने सिस्टम का x86-64 आर्काइव खोलें और उसमें `QUICKSTART.md` पढ़ें। पाँचों उपकरणों को सीधे चलाने के लिए कंपाइलर की ज़रूरत नहीं है।

## स्रोत से बनाएँ और चलाएँ

Linux या Windows x86-64 पर Git, Python 3.9+ और JDK 17+ चाहिए। Linux पर Clang 18 और Windows पर LLVM (Clang, LLD) और Windows SDK भी चाहिए।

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

Windows पर `.\build\api-check.exe --help` जैसे आदेश चलाएँ। केवल एक उपकरण बनाने के लिए `python build.py` के बाद उसका नाम दें, जैसे `python build.py api-check`।

पहली बार बिल्ड करने पर स्क्रिप्ट Bhash 0.34.0 का JAR डाउनलोड करके उसका SHA-256 जाँचती है। यह BhashOpenSSL के [निर्धारित संस्करण](https://github.com/bhashitva/bhash-openssl/tree/ecc9ce2769e6f166b4498e3bcd7d515d577fe30c) को `.openssl/` में लाती है और उसके Bhash स्रोत के साथ पाँचों उपकरणों को कंपाइल करती है।

## प्रमाणपत्र प्रहरी

`cert-watch` एक ही आदेश में स्थानीय X.509 प्रमाणपत्र और TLS सर्वर जाँचता है। यह जारीकर्ता, UTC में समाप्ति का समय और बचे हुए दिन दिखाता है। किसी एक लक्ष्य की जाँच विफल होने पर भी बाकी लक्ष्य जाँचे जाते हैं।

### अपनी फ़ाइलें जाँचें

```sh
./build/cert-watch --file server.pem --file server.der
./build/cert-watch --days 7 --file server.pem
./build/cert-watch --json --file "प्रमाण पत्र.pem" localhost:4433 --ca ca.pem
```

हर `--file` के साथ एक PEM या DER प्रमाणपत्र दें। फ़ाइल की जाँच में संरचना और वैधता की तारीखें पढ़ी जाती हैं। सर्वर की जाँच में BhashOpenSSL TLS 1.3 के दौरान प्रमाणपत्र की शृंखला और DNS नाम या IP पता सत्यापित करता है।

`cert-watch` और `api-check` दोनों P-384 जारीकर्ता के SHA-384 वाले ECDSA हस्ताक्षर सत्यापित करते हैं। सर्वर की कुंजी P-256 भी हो सकती है।

### सर्वर जाँचें

```sh
./build/cert-watch --ca ca.pem --name server.example.test 127.0.0.1:4433
./build/cert-watch bhashitva.org
./build/cert-watch --dns 192.0.2.53:53 example.com api.example.com:8443
```

डिफ़ॉल्ट रूप से सिस्टम का DNS रिज़ॉल्वर इस्तेमाल होता है। अपना TCP DNS रिज़ॉल्वर चुनने के लिए `--dns IP:PORT` दें और उदाहरण में `192.0.2.53:53` की जगह उसका पता लिखें। पोर्ट का डिफ़ॉल्ट 443 है। IPv6 के लिए `[::1]:4433` लिखें। `--name` से अपेक्षित DNS नाम और SNI तय होते हैं। `--ca` के बिना BhashOpenSSL अपने डिफ़ॉल्ट विश्वास भंडार का उपयोग करता है। विकल्प पूरे आदेश पर लागू होते हैं।

### चेतावनी बदलें

डिफ़ॉल्ट सीमा 30 दिन है। [watch.bhash](apps/cert-watch/watch.bhash) में `चेतावनीदिन` को 7 करें, फिर `python build.py` चलाएँ। यदि किसी प्रमाणपत्र के 12 दिन बाकी हैं, तो अब उसकी स्थिति **ठीक** होगी। उसी फ़ाइल पर `--days 30` देने से फिर **चेतावनी** मिलेगी।

सीमा में ठीक उतने दिन भी शामिल हैं। बचे हुए दिनों में अधूरा दिन पूरा गिना जाता है। `--days 0` से अग्रिम चेतावनी बंद होती है।

| निकास कोड | मतलब |
| --- | --- |
| 0 | सभी जाँच ठीक हैं या सहायता दिखाई गई है |
| 1 | कम से कम एक प्रमाणपत्र जल्द समाप्त होगा |
| 2 | कोई प्रमाणपत्र समाप्त हो चुका है, अभी वैध नहीं है या जाँच विफल हुई है |
| 3 | आदेश के विकल्प गलत हैं |

`--json` हर लक्ष्य के लिए एक JSON पंक्ति देता है। एकाधिक लक्ष्यों में सबसे बड़ा निकास कोड मिलता है। [अंग्रेज़ी निर्देशों](README.en.md) में JSON फ़ील्ड, बिल्ड विकल्प और परीक्षण दिए हैं।

## रिलीज़ मुहर

`release-sign` किसी भी फ़ाइल के बाइट पर SHA-256 से हस्ताक्षर करता है और उन्हें अलग बाइनरी फ़ाइल में लिखता है। कुंजी से हस्ताक्षर की विधि चुनी जाती है। RSA-2048 के लिए PKCS#1 v1.5 और P-256 के लिए ECDSA इस्तेमाल होता है।

### हस्ताक्षर बनाएँ और जाँचें

नई परीक्षण निर्देशिका में `release.zip` रखें और `release-sign` को अपने PATH में जोड़ें। उदाहरण में OpenSSL से परीक्षण कुंजी बनती है। निजी कुंजी अपने पास रखें।

```sh
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out private.pem
openssl pkey -in private.pem -pubout -out public.pem
release-sign sign --key private.pem --out release.zip.sig release.zip
release-sign verify --key public.pem --signature release.zip.sig release.zip
openssl dgst -sha256 -verify public.pem -signature release.zip.sig release.zip
```

सफल जाँच पर OpenSSL `Verified OK` दिखाता है। RSA के लिए पहले आदेश में `-algorithm RSA -pkeyopt rsa_keygen_bits:2048` दें। जाँच करने वाले को प्रकाशक की सार्वजनिक कुंजी किसी विश्वसनीय माध्यम से मिलनी चाहिए।

हस्ताक्षर बनाने के लिए बिना पासवर्ड की निजी कुंजी दें। कुंजी का डिफ़ॉल्ट प्रारूप PEM है। DER के लिए `--key-format DER` जोड़ें। `--out` में नया पथ दें। यदि फ़ाइल पहले से मौजूद है, तो आदेश विफल होता है और पुरानी फ़ाइल सुरक्षित रहती है।

### स्वचालन

`--json` से एक JSON पंक्ति मिलती है। `status` में `signed`, `verified`, `invalid` या `error` आता है। निकास कोड 0 सफलता, 1 अमान्य हस्ताक्षर, 2 कुंजी या फ़ाइल की त्रुटि और 3 गलत आदेश बताता है।

[Bhash स्रोत](apps/release-sign/sign.bhash) में फ़ाइल पढ़ने और हस्ताक्षर करने का क्रम देखें। OpenSSL के साथ दोनों दिशाओं में जाँच के लिए `python tests/test_release_sign.py` चलाएँ।

## एपीआई जाँच

`api-check` एक HTTPS अनुरोध भेजता है। BhashOpenSSL पहले TLS 1.3 में प्रमाणपत्र की शृंखला और सर्वर का नाम या IP जाँचता है। फिर उपकरण HTTP/1.1 का उत्तर पढ़ता है और आपकी शर्तें जाँचता है।

```sh
./build/api-check https://localhost:8443/health --ca ca.pem --expect 200 --contains ready
./build/api-check https://localhost:8443/items --ca ca.pem --header "Content-Type: application/json" --data-file item.json --expect 201 --json
./build/api-check https://127.0.0.1:8443/health --ca ca.pem --name api.example.test
```

पहले उदाहरण में उत्तर का कोड 200 होना चाहिए और बॉडी में `ready` मिलना चाहिए। `--expect` के बिना कोई भी 2xx कोड सफल माना जाता है। `--contains` में बड़े और छोटे अक्षरों का अंतर मायने रखता है।

- डिफ़ॉल्ट विधि GET है। `--data TEXT` या `--data-file FILE` देने पर POST चुना जाता है। `--method` से GET, HEAD, POST, PUT, PATCH या DELETE चुनें। हर अतिरिक्त शीर्षक के लिए `--header "Name: value"` दें।
- `--ca` से विश्वसनीय CA का PEM बंडल दें। इसके बिना डिफ़ॉल्ट विश्वास भंडार इस्तेमाल होता है। `--name` से अपेक्षित DNS नाम, SNI और HTTP Host तय होते हैं।
- mTLS के लिए `--cert FILE --key FILE` में क्लाइंट का PEM प्रमाणपत्र और निजी कुंजी साथ दें।
- डिफ़ॉल्ट रूप से सिस्टम का DNS रिज़ॉल्वर इस्तेमाल होता है। अपना TCP DNS रिज़ॉल्वर चुनने के लिए `--dns IP:PORT` दें। नाम का पता मिलने के बाद `--timeout` TCP, TLS और HTTP के लिए कुल समय सेकंड में तय करता है। डिफ़ॉल्ट 15 सेकंड है।
- सामान्य मोड में HTTP शीर्षक और बॉडी stdout पर और हिंदी परिणाम stderr पर मिलता है। `--json` एक JSON पंक्ति देता है। `body_base64` से मूल बॉडी के बाइट वापस पाए जा सकते हैं।

अनुरोध और उत्तर की बॉडी की सीमा 1 MiB है। हर आदेश में एक अनुरोध भेजा जाता है। रीडायरेक्ट का कोड भी उसी उत्तर के रूप में मिलता है।

| निकास कोड | मतलब |
| --- | --- |
| 0 | जाँच सफल या सहायता दिखाई गई |
| 1 | HTTP कोड या बॉडी अपेक्षा से अलग |
| 2 | फ़ाइल, नेटवर्क, TLS, समय सीमा या HTTP उत्तर में त्रुटि |
| 3 | गलत URL या विकल्प |

[अनुरोध बनाने का Bhash स्रोत](apps/api-check/request.bhash) और [उत्तर पढ़ने का स्रोत](apps/api-check/response.bhash) देखें। स्थानीय HTTPS सर्वर के साथ परीक्षण के लिए `python tests/test_api_check.py` चलाएँ।

## सुरक्षित साझा

`secure-share` से किसी फ़ाइल को पासवाक्य के साथ एन्क्रिप्ट करें। प्राप्तकर्ता उसी पासवाक्य से उसे Linux या Windows पर खोल सकता है। केवल यह उपकरण बनाने के लिए `python build.py secure-share` चलाएँ।

### फ़ाइल भेजें और खोलें

भेजने वाला Linux पर यह आदेश चलाए और पासवाक्य दो बार दर्ज करे।

```sh
./build/secure-share encrypt report.zip --out report.bhgcm
```

`report.bhgcm` भेजें और पासवाक्य अलग माध्यम से दें। Windows पर प्राप्तकर्ता यह आदेश चलाए और पासवाक्य एक बार दर्ज करे।

```powershell
.\build\secure-share.exe decrypt report.bhgcm --out received.zip
```

दोनों आदेश दोनों प्लेटफ़ॉर्म पर चलते हैं। टर्मिनल पर पासवाक्य टाइप करते समय अक्षर दिखाई नहीं देते। मूल फ़ाइल सुरक्षित रहती है। `--out` में नया पथ दें। यदि उस नाम की फ़ाइल पहले से मौजूद है, तो उपकरण उसे बदलने से इनकार करता है।

`BHGCM001` प्रारूप में BhashOpenSSL AES-256-GCM और PBKDF2-HMAC-SHA256 का उपयोग करता है। हर बार एन्क्रिप्शन के लिए नया सॉल्ट और नॉन्स बनता है। डिक्रिप्शन के दौरान लिखी गई अस्थायी फ़ाइल को टैग की जाँच सफल होने के बाद ही अंतिम नाम मिलता है। गलत पासवाक्य या बदली हुई फ़ाइल से अंतिम आउटपुट नहीं बनता।

### स्क्रिप्ट में उपयोग

```sh
./build/secure-share encrypt report.zip --out report.bhgcm --pass-file private.txt --json
```

`--pass-file` निजी फ़ाइल की पहली पंक्ति पढ़ता है। पासवाक्य 1 से 1023 बाइट का हो सकता है। `--json` में स्थिति, प्रारूप और हिंदी संदेश मिलता है।

| निकास कोड | मतलब |
| --- | --- |
| 0 | फ़ाइल तैयार हुई या सहायता दिखाई गई |
| 1 | डिक्रिप्शन विफल हुआ। पासवाक्य, फ़ाइल का प्रारूप और फ़ाइल में बदलाव जाँचें। |
| 2 | पासवाक्य पढ़ने, पुष्टि करने, फ़ाइल खोलने या लिखने में त्रुटि |
| 3 | गलत आदेश या विकल्प |

[Bhash स्रोत](apps/secure-share/share.bhash) देखें। फ़ाइल के बाइट और बदलाव की जाँच के लिए `python tests/test_secure_share.py` चलाएँ।

## स्थानीय प्रमाणपत्र प्रबंधक

`dev-cert` विकास के लिए निजी CA बनाता है। उससे सर्वर और क्लाइंट के लिए अलग-अलग TLS प्रमाणपत्र जारी करें। हर पहचान की अपनी RSA-2048 कुंजी होती है। अकेले प्रबंधक को बनाने के लिए `python build.py dev-cert` चलाएँ।

### CA और प्रमाणपत्र बनाएँ

```sh
./build/dev-cert init --dir build/dev-ca
./build/dev-cert server localhost --dir build/dev-ca --dns api.example.test
./build/dev-cert client alice --dir build/dev-ca
./build/dev-cert verify localhost --dir build/dev-ca --json
./build/dev-cert renew localhost --dir build/dev-ca --days 60
```

`init` के लिए नया पथ दें। इसमें `ca.pem` और `ca.key` बनते हैं। हर पहचान के लिए `NAME.pem` और `NAME.key` बनते हैं। निजी कुंजियाँ बिना पासवर्ड के PEM में रहती हैं। केवल `ca.pem` को विश्वास के लिए दें और `ca.key` अपने पास रखें। सिस्टम के विश्वास भंडार में बदलाव नहीं होता।

- नाम में 1–64 छोटे अंग्रेज़ी अक्षर, अंक, बिंदु, हाइफ़न या अंडरस्कोर रखें। सर्वर का नाम मान्य DNS नाम होना चाहिए। `localhost` के साथ `127.0.0.1` भी जुड़ता है। अतिरिक्त नाम या IPv4 पते के लिए `--dns` या `--ip` दोहरा सकते हैं।
- CA की डिफ़ॉल्ट वैधता 3650 दिन और सर्वर या क्लाइंट की 30 दिन है। `--days` में 1 से 3650 दें। जारी प्रमाणपत्र CA से आगे वैध नहीं रहता।
- `verify` समय, हस्ताक्षर, भूमिका, नाम और निजी कुंजी का मिलान जाँचता है। `renew` पुराने प्रमाणपत्र की जाँच करके उसी कुंजी और वैकल्पिक नामों के साथ नया क्रमांक देता है। समाप्त प्रमाणपत्र का भी नवीकरण होता है यदि CA अभी वैध है। नवीकरण के बाद सेवा को नया प्रमाणपत्र पढ़ाएँ।

### mTLS का स्थानीय उदाहरण

पहले टर्मिनल में OpenSSL का परीक्षण सर्वर चलाएँ। `-Verify 1` क्लाइंट प्रमाणपत्र अनिवार्य करता है।

```sh
openssl s_server -accept 127.0.0.1:8443 -tls1_3 -www -Verify 1 -verify_return_error -CAfile build/dev-ca/ca.pem -cert build/dev-ca/localhost.pem -key build/dev-ca/localhost.key
```

दूसरे टर्मिनल में एपीआई जाँच से `alice` के रूप में अनुरोध भेजें।

```sh
./build/api-check https://localhost:8443/ --ca build/dev-ca/ca.pem --cert build/dev-ca/alice.pem --key build/dev-ca/alice.key --expect 200
```

`--json` में स्थिति, भूमिका और UTC में समाप्ति का समय मिलता है। निकास कोड 0 सफलता, 1 पहचान की जाँच विफल, 2 CA या फ़ाइल की त्रुटि और 3 गलत विकल्प बताता है। [Bhash स्रोत](apps/dev-cert/) देखें और `python tests/test_dev_cert.py` से परीक्षण चलाएँ।
