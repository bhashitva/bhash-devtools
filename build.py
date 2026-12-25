"""Build the native Bhash applications against a pinned BhashOpenSSL source tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parent
APPS = {
    "cert-watch": "प्रहरीचलाओ",
    "release-sign": "मुहरचलाओ",
    "api-check": "एपीआईचलाओ",
    "secure-share": "साझाचलाओ",
    "dev-cert": "प्रबंधकचलाओ",
}
NETWORK_APPS = ("cert-watch", "api-check")
BUILD = ROOT / "build"
LIB = ROOT / ".openssl"
REVISION = "ecc9ce2769e6f166b4498e3bcd7d515d577fe30c"
PREVIOUS_REVISION = "d8b0f87df239db8289e7a16616e0f5e11b34ae51"
COMPILER = "https://github.com/bhashitva/bhash/releases/download/bhash-0.34.0/bhash-compiler-0.34.0.jar"
SHA256 = "8f8ac2799220962dd55eabb91758217dbcefbf3777faa687d13be6e53190799b"


def run(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def dependencies():
    if not LIB.exists():
        run("git", "init", "-q", LIB)
        head = None
    else:
        head = subprocess.check_output(["git", "-C", LIB, "rev-parse", "HEAD"], text=True).strip()
        if head not in (REVISION, PREVIOUS_REVISION) or subprocess.check_output(
                ["git", "-C", LIB, "status", "--porcelain"]):
            sys.exit("Expected a clean .openssl checkout at " + REVISION)
    if head != REVISION:
        run("git", "-C", LIB, "fetch", "--depth=1",
            "https://github.com/bhashitva/bhash-openssl.git", REVISION)
        run("git", "-C", LIB, "checkout", "--detach", REVISION)
    jar = Path(os.environ.get("BHASH_COMPILER_JAR", ROOT / "compiler.jar")).resolve()
    if not jar.exists() and "BHASH_COMPILER_JAR" not in os.environ:
        urlretrieve(COMPILER, jar)
    if hashlib.sha256(jar.read_bytes()).hexdigest() != SHA256:
        sys.exit("Expected the Bhash 0.34.0 release JAR. Check " + str(jar))
    return jar


def messages(app):
    # The freestanding scalar backend uses byte buffers. Generate Bhash writers
    # from readable UTF-8 literals, returning the first byte after each string.
    lines = []
    for name, value in json.loads((app / "messages.json").read_text(encoding="utf-8")).items():
        data = value.encode()
        lines.append(f"फलन {name}(स्थान: पूर्णांक) -> पूर्णांक {{")
        for offset in range(0, len(data), 8):
            chunk = data[offset:offset + 8]
            if len(chunk) == 8:
                word = int.from_bytes(chunk, "little", signed=True)
                lines.append(f"    शब्दलिखो(स्थान + {offset}, {word});")
            else:
                word = int.from_bytes(chunk, "big")
                lines.append(f"    पीकेस्थिर(स्थान + {offset + len(chunk)}, {len(chunk)}, {word});")
        lines.extend([f"    लौटाओ स्थान + {len(data)};", "}", ""])
    path = BUILD / f"{app.name}-messages.bhash"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def resolver_emitter():
    # Add one native primitive to a build-local copy of the pinned emitter.
    # The upstream checkout stays clean, and non-network apps stay freestanding.
    source = (LIB / "tools/EmitStatic.java").read_text(encoding="utf-8")
    marker = "        var seen = new HashSet<Integer>();"
    if source.count(marker) != 1:
        sys.exit("Unsupported BhashOpenSSL emitter layout")
    binding = r'''        output.append("declare i64 @bhash_system_resolve(i64, i64, i64, i64)\n");
        primitives.put("प्रणालीपतासूची", """
            i64 (i64 %name, i64 %port, i64 %dest, i64 %capacity) {
              %count = call i64 @bhash_system_resolve(i64 %name, i64 %port, i64 %dest, i64 %capacity)
              ret i64 %count
            }
            """);
'''
    path = BUILD / "EmitStatic.java"
    path.write_text(source.replace(marker, binding + marker), encoding="utf-8")
    return path


def compile_bhash(jar, windows, name):
    app = ROOT / "apps" / name
    entry = APPS[name]
    sources = []
    for manifest in ("library_sources.txt", "pki_sources.txt"):
        sources.extend(LIB / line for line in (LIB / "src" / manifest).read_text().splitlines() if line)
    emitter = LIB / "tools/EmitStatic.java"
    if name in NETWORK_APPS:
        emitter = resolver_emitter()
        sources.append(ROOT / "apps/shared/tls.bhash")
    if name == "secure-share":
        sources.append(app / "platform" / ("windows.bhash" if windows else "linux.bhash"))
    sources += [messages(app), *sorted(app.glob("*.bhash"))]
    target = []
    if windows:
        sources.extend(LIB / "src" / f"windows_{part}.bhash" for part in ("platform", "socket", "file"))
        # Reuse the upstream UTF-16 argv and trust-store startup with our own entry.
        startup = (LIB / "src/windows_start.bhash").read_text(encoding="utf-8")
        startup = startup.replace("पीकेचलाई(गिनती, सूची)", f"{entry}(गिनती, सूची)")
        path = BUILD / f"{name}-windows_start.bhash"
        path.write_text(startup, encoding="utf-8")
        sources.append(path)
        exports = LIB / "src/windows_pki_exports.txt"
        target = ["windows"]
    else:
        exports = BUILD / f"{name}-exports.txt"
        exports.write_text(f"bhash_cli_main = {entry}(पूर्णांक, पूर्णांक) -> पूर्णांक\n", encoding="utf-8")
    run("java", "-Dfile.encoding=UTF-8", "--class-path", jar, emitter,
        ",".join(str(path) for path in sources), exports, BUILD / f"{name}.ll", *target, cwd=LIB)


def link(windows, name):
    if windows:
        llvm = Path(os.environ.get("BHASH_LLVM_BIN", r"C:\Program Files\LLVM\bin"))
        clang = llvm / "clang.exe"
        if not clang.exists():
            clang = Path(shutil.which("clang.exe"))
        sdk = os.environ.get("BHASH_WINDOWS_SDK_UM_LIB")
        if not sdk:
            kits = Path(os.environ["ProgramFiles(x86)"]) / "Windows Kits/10/Lib"
            sdk = max(kits.glob("*/um/x64/kernel32.lib")).parent
        target = "x86_64-pc-windows-msvc"
    else:
        clang = os.environ.get("CC", "clang-18")
        target = "x86_64-unknown-linux-gnu"
    obj = BUILD / f"{name}.o"
    run(clang, "--target=" + target, "-O2", "-ffunction-sections", "-mllvm",
        "-disable-loop-idiom-all", "-c", BUILD / f"{name}.ll", "-o", obj)
    objects = [obj]
    if name in NETWORK_APPS:
        resolver = BUILD / "system_dns.o"
        flags = ["-std=c17", "-O2", "-Wall", "-Wextra", "-Werror"]
        if windows:
            include = Path(sdk).parents[3] / "Include" / Path(sdk).parents[1].name
            flags += ["-ffreestanding", "-fno-stack-protector"]
            for part in ("um", "shared", "ucrt"):
                flags += ["-isystem", include / part]
        else:
            flags += ["-D_POSIX_C_SOURCE=200112L"]
        run(clang, "--target=" + target, *flags, "-c", ROOT / "apps/shared/system_dns.c", "-o", resolver)
        objects.append(resolver)
    if windows:
        run(clang.with_name("lld-link.exe"), "/nodefaultlib", "/machine:x64", "/subsystem:console",
            "/opt:ref", "/entry:bhash_windows_start", f"/out:build/{name}.exe", *objects,
            "/libpath:" + str(sdk), "kernel32.lib", "bcrypt.lib", "ws2_32.lib",
            "advapi32.lib", "crypt32.lib", "shell32.lib")
    elif name in NETWORK_APPS:
        run(clang, "--target=" + target, LIB / "tools/linux_syscall.S", *objects, "-o", BUILD / name)
    else:
        run(clang, "--target=" + target, "-nostdlib", "-static", LIB / "tools/pki_start.S",
            LIB / "tools/linux_syscall.S", obj, "-o", BUILD / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", nargs="?", choices=APPS, help="build one app (default: all)")
    args = parser.parse_args()
    if sys.platform not in ("win32", "linux") or platform.machine().lower() not in ("amd64", "x86_64"):
        sys.exit("Requires Linux or Windows x86-64")
    BUILD.mkdir(exist_ok=True)
    windows = sys.platform == "win32"
    jar = dependencies()
    for name in [args.app] if args.app else APPS:
        compile_bhash(jar, windows, name)
        link(windows, name)
