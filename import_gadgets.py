"""Import only the verified device sprites for a private local build."""

import hashlib
import sys
import zipfile
from pathlib import Path

SHEETS = {
    "Earbuds": "4a97aa04aeb6f8c1bb66de0adf4127e5752c972acdd68d138c82a07e8a544b55",
    "Headphones": "1a51f43b368252064fb5d13bd0229eb2151b24385006c53e4ba2bbfd866dffa3",
    "Speaker": "6ff8670dba409709430d3e79ab7a959d3a6d21f6e91ad161a3a9bf8a42296d69",
}

if __name__ == "__main__":
    dest = Path(__file__).parent / "island" / "Gadgets"
    with zipfile.ZipFile(sys.argv[1]) as archive:
        for name, digest in SHEETS.items():
            data = archive.read(f"DynamicIsland-1.28.0/Gadgets/{name}.png")
            if hashlib.sha256(data).hexdigest() != digest:
                raise SystemExit(f"Unexpected sprite sheet for {name}")
            dest.mkdir(exist_ok=True)
            (dest / f"{name}.png").write_bytes(data)
