"""Extract only the SC2 Man-at-Arms high model from the installed XOR ZIP."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import io

class XorArchive(io.BufferedIOBase):
    def __init__(self, path):
        self.source = path.open("rb")
        self.table = bytes(i ^ 0x55 for i in range(256))
    def read(self, size=-1): return self.source.read(size).translate(self.table)
    def seek(self, offset, whence=0): return self.source.seek(offset, whence)
    def tell(self): return self.source.tell()
    def seekable(self): return True
    def readable(self): return True
    def close(self):
        self.source.close()
        super().close()

root = Path(__file__).resolve().parents[2]
archive = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2\assets\assets.v")
member = "meshes/characters/man_of_arms/man_of_arms.high.model"
target = root / "output/shc2-men-at-arms/uv-guide-v1/man_of_arms.high.model"
target.parent.mkdir(parents=True, exist_ok=True)
with XorArchive(archive) as source, ZipFile(source) as package:
    payload = package.read(member)
target.write_bytes(payload)
print(target, len(payload), hashlib.sha256(payload).hexdigest())
