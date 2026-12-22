"""Prepare a clean Windows bundle from verified CI artifacts only."""
import hashlib
import importlib.metadata
import shutil
import tarfile
import tempfile
import zstandard
import sys
from pathlib import Path

app = Path("dist/AudioWatermark")
tools = app / "_internal/bin"
tools.mkdir()
licenses = app / "licenses"
shutil.copytree("payload/licenses", licenses)
src = Path("payload/sources")
def collect_notices(stream, target, depth=0):
    """Read only regular license files, never extract archive paths."""
    with tarfile.open(fileobj=stream, mode="r|*") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            name = Path(entry.name).name
            if depth == 0 and name.endswith((".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tar")):
                with tempfile.TemporaryFile() as tmp:
                    shutil.copyfileobj(tar.extractfile(entry), tmp)
                    tmp.seek(0)
                    collect_notices(tmp, target, 1)
            if (name.lower().split(".")[0] in ("copying", "copyright", "license", "licence", "authors", "notice")
                    and len(Path(entry.name).parts) <= 4 and entry.size < 500000):
                target.mkdir(parents=True, exist_ok=True)
                data = tar.extractfile(entry).read()
                (target / (hashlib.sha256(data).hexdigest()[:8] + "-" + name)).write_bytes(data)


for archive in src.glob("*-src.tar.*"):
    with archive.open("rb") as raw:
        stream = zstandard.ZstdDecompressor().stream_reader(raw) if archive.suffix == ".zst" else raw
        collect_notices(stream, licenses / archive.name.split("-src.tar")[0])
for path in Path("payload/bin").iterdir():
    if path.name in ("audiowmark.exe", "ffmpeg.exe") or (
            path.name.startswith("cyg") and path.suffix == ".dll"):
        shutil.copy2(path, tools)
    else:
        raise ValueError(f"Unexpected dependency {path}")
for required in ("audiowmark.exe", "ffmpeg.exe", "cygwin1.dll"):
    if not (tools / required).is_file():
        raise FileNotFoundError(required)
for name in ("LICENSE", "README.md", "THIRD_PARTY.md", "VERSION.txt"):
    shutil.copy2(name, app)
shutil.copy2(src / "packages.txt", licenses / "Cygwin-packages.txt")
shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python-LICENSE.txt")
for term in (Path(sys.base_prefix) / "tcl").rglob("license.terms"):
    shutil.copy2(term, licenses / (term.parent.name + "-license.terms"))
for package in ("pyinstaller", "tkinterdnd2"):
    dist = importlib.metadata.distribution(package)
    for entry in dist.files:
        if ".dist-info/licenses/" in str(entry):
            shutil.copy2(entry.locate(), licenses / (package + "-" + entry.name))
for f in ("LICENSE", "THIRD_PARTY.md"):
    shutil.copy2(f, src)
shutil.copytree("packaging", src / "packaging", ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(".github/workflows", src / "workflows")
shutil.copytree(licenses, src / "licenses")
with (src / "SHA256SUMS").open("w", encoding="utf8") as file:
    for p in sorted(src.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS":
            with p.open("rb") as data:
                print(hashlib.file_digest(data,"sha256").hexdigest(), " " + p.name, file=file)
if list(app.rglob("*.key")) or list(app.rglob("audiowmark_key.txt")):
    raise ValueError("Unexpected key in release")
shutil.make_archive("dist/AudioWatermark-4.1.1-sources", "zip", root_dir=src)
