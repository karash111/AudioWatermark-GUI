"""Build a closed list of Cygwin dependencies and archive matching source packages."""
import gzip
import hashlib
import lzma
from pathlib import Path
import re
import shutil
import subprocess
import pefile

root = Path("C:/awcyg")
bin_dir = Path("payload/bin")
sources = Path("payload/sources")
mirror = "https://mirrors.kernel.org/sourceware/cygwin/"


def download(url, path, digest):
    subprocess.run(["curl.exe", "-fLsS", "--retry", "4", url, "-o", path], check=True)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha512").hexdigest() != digest:
            raise ValueError(path)


pending = [bin_dir / "audiowmark.exe"]
while pending:
    with pefile.PE(str(pending.pop()), fast_load=True) as pe:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        for entry in pe.DIRECTORY_ENTRY_IMPORT:
            name = entry.dll.decode().lower()
            if name.startswith("cyg") and not (bin_dir / name).exists():
                shutil.copy2(root / "bin" / name, bin_dir / name)
                pending.append(bin_dir / name)

installed = {line.split()[0]: line.split()[1] for line in
             (root / "etc/setup/installed.db").read_text().splitlines() if len(line.split()) >= 2}
index = lzma.open("setup.xz", "rt", errors="replace").read().split("\n@ ")
records = {s.split("\n", 1)[0]: s for s in index}
missing = {p.name.lower() for p in bin_dir.glob("*.dll")}
manifest = []
for pkg, filename in installed.items():
    listing = root / "etc/setup" / (pkg + ".lst.gz")
    if not listing.exists():
        continue
    with gzip.open(listing, "rt", errors="replace") as f:
        dlls = missing.intersection(Path(line.strip()).name.lower() for line in f)
    if not dlls:
        continue
    missing -= dlls
    print(pkg, filename, dlls, flush=True)
    versions = re.split(r"(?m)^version: ", records[pkg])[1:]
    matches = [s for s in versions if Path(filename).name.startswith(
        pkg + "-" + s.splitlines()[0].strip() + ".tar.") or
        Path(filename).name.startswith(pkg + "-" + s.splitlines()[0].strip() + "-x86_64.tar.")]
    if not matches:
        raise ValueError(f"Unknown package {pkg}: {filename}")
    stanza = matches[0]
    src, size, digest = re.search(r"(?m)^source: (\S+) (\d+) (\w+)", stanza).groups()
    archive = sources / Path(src).name
    if not archive.exists():
        download(mirror + src, archive, digest)
    manifest.append(f"{filename} {','.join(sorted(dlls))} {mirror}{src} {digest}")
if missing or not manifest:
    raise ValueError(f"Missing source packages: {missing}")
(sources / "packages.txt").write_text("\n".join(manifest), encoding="utf8")

