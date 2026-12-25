# Bhash Devtools

[English](README.en.md)

दोनों उपकरण Bhash में लिखे हैं और BhashOpenSSL का उपयोग करते हैं।

- [प्रमाणपत्र प्रहरी](#प्रमाणपत्र-प्रहरी) से प्रमाणपत्रों की समाप्ति जाँचें।
- [रिलीज़ मुहर](#रिलीज़-मुहर) से रिलीज़ फ़ाइल पर हस्ताक्षर करें और उन्हें सत्यापित करें।

## बनाएँ और चलाएँ

Linux या Windows x86-64 पर Git, Python 3.9+ और JDK 17+ चाहिए। Linux पर Clang 18 और Windows पर LLVM (Clang, LLD) और Windows SDK भी चाहिए।

```sh
git clone https://github.com/bhashitva/bhash-devtools.git
cd bhash-devtools
python build.py
./build/cert-watch --help
./build/release-sign --help
```

Windows पर `.\build\cert-watch.exe --help` और `.\build\release-sign.exe --help` चलाएँ। केवल एक उपकरण बनाने के लिए `python build.py cert-watch` या `python build.py release-sign` चलाएँ।

पहली बार बिल्ड करने पर स्क्रिप्ट Bhash 0.34.0 का JAR डाउनलोड करके उसका SHA-256 जाँचती है। यह BhashOpenSSL के [निर्धारित संस्करण](https://github.com/bhashitva/bhash-openssl/tree/d8b0f87df239db8289e7a16616e0f5e11b34ae51) को `.openssl/` में लाती है और उसके Bhash स्रोत के साथ दोनों उपकरणों को कंपाइल करती है।

## प्रमाणपत्र प्रहरी

`cert-watch` एक ही आदेश में स्थानीय X.509 प्रमाणपत्र और TLS सर्वर जाँचता है। यह जारीकर्ता, UTC में समाप्ति का समय और बचे हुए दिन दिखाता है। किसी एक लक्ष्य की जाँच विफल होने पर भी बाकी लक्ष्य जाँचे जाते हैं।

### अपनी फ़ाइलें जाँचें

```sh
./build/cert-watch --file server.pem --file server.der
./build/cert-watch --days 7 --file server.pem
./build/cert-watch --json --file "प्रमाण पत्र.pem" localhost:4433 --ca ca.pem
```

हर `--file` के साथ एक PEM या DER प्रमाणपत्र दें। फ़ाइल की जाँच में संरचना और वैधता की तारीखें पढ़ी जाती हैं। सर्वर की जाँच में BhashOpenSSL TLS 1.3 के दौरान प्रमाणपत्र की शृंखला और DNS नाम या IP पता सत्यापित करता है।

### सर्वर जाँचें

```sh
./build/cert-watch --ca ca.pem --name server.example.test 127.0.0.1:4433
./build/cert-watch --dns 192.0.2.53:53 example.com api.example.com:8443
```

दूसरे उदाहरण में `192.0.2.53:53` की जगह अपने TCP DNS रिज़ॉल्वर का पता दें। `localhost` और IP पते के लिए रिज़ॉल्वर की ज़रूरत नहीं है। पोर्ट का डिफ़ॉल्ट 443 है। IPv6 के लिए `[::1]:4433` लिखें। `--name` से अपेक्षित DNS नाम और SNI तय होते हैं। `--ca` के बिना BhashOpenSSL अपने डिफ़ॉल्ट विश्वास भंडार का उपयोग करता है। विकल्प पूरे आदेश पर लागू होते हैं।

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
