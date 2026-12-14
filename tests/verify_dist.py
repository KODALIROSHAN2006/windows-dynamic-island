"""Check the release bundle in CI after package.ps1 completes."""

from hashlib import file_digest, sha256
from pathlib import Path
from zipfile import ZipFile

from island import __version__


def verify(dist: Path) -> None:
    stem = f"DynamicIslandPython-{__version__}-windows-x64"
    exe = "DynamicIslandPython.exe"
    portable = f"{stem}-portable.zip"
    expected = {exe, portable, f"{stem}-setup.exe"}
    manifest = (dist / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
    checksums = {name: digest for digest, name in (line.split() for line in manifest)}
    if len(manifest) != len(expected) or set(checksums) != expected:
        raise ValueError("Unexpected release files")
    for name, digest in checksums.items():
        with (dist / name).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum mismatch for {name}")
    with ZipFile(dist / portable) as bundle:
        if bundle.testzip() or any("audit" in n.lower() for n in bundle.namelist()):
            raise ValueError("Damaged archive or unexpected audit files")
        with bundle.open(exe) as binary:
            digest_bytes = sha256()
            for block in iter(lambda: binary.read(1024 * 1024), b""):
                digest_bytes.update(block)
            if digest_bytes.hexdigest() != checksums[exe]:
                raise ValueError("Portable executable differs from standalone build")
        for path in (
            "LICENSE",
            "CREDITS.md",
            "LUCIDE-LICENSE.txt",
            "COPYING-GPL-3.0.txt",
            "README.md",
            "docs/GUIDE.md",
            "docs/images/now-playing.png",
            "docs/images/pair.gif",
            "docs/images/Weather.png",
        ):
            if bundle.read(path) != Path(path).read_bytes():
                raise ValueError(f"Outdated portable file {path}")


if __name__ == "__main__":
    verify(Path("dist"))
