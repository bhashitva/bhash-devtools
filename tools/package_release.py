"""Package only the five executables and the bilingual quickstart."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import APPS, BUILD


def package(version):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version):
        raise SystemExit("Expected a tag such as v0.1.0")
    windows = sys.platform == "win32"
    platform = "windows" if windows else "linux"
    suffix = ".exe" if windows else ""
    name = f"bhash-devtools-{version}-{platform}-x86_64"
    output = BUILD / "release"
    output.mkdir(exist_ok=True)
    files = [app + suffix for app in APPS]
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        stage = Path(temp) / name
        stage.mkdir()
        for file in files:
            binary = shutil.copy2(BUILD / file, stage / file)
            if not windows:
                os.chmod(binary, 0o755)
        shutil.copy2(ROOT / "QUICKSTART.md", stage)
        archive = shutil.make_archive(str(output / name), "zip" if windows else "gztar",
                                      root_dir=temp, base_dir=name)

    # Test what users download, including the archive's executable permissions.
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        shutil.unpack_archive(archive, temp)
        extracted = Path(temp) / name
        if {item.name for item in extracted.iterdir()} != {*files, "QUICKSTART.md"}:
            raise SystemExit("Unexpected archive contents")
        for file in files:
            result = subprocess.run([extracted / file, "--help"], cwd=extracted, capture_output=True,
                                    check=True, timeout=30)
            help_text = result.stdout.decode("utf-8")
            if not help_text.strip():
                raise SystemExit(f"No help output from {file}")
            print(f"Checked {file} from {Path(archive).name}")


if __name__ == "__main__":
    package(os.environ["TAG"])
