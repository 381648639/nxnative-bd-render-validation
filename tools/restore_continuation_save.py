"""Restore a private game-generated save for continuing the same source tests."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

runtime,archive=map(Path,sys.argv[1:3])
record={}
with zipfile.ZipFile(archive) as z:
    assert set(z.namelist())=={'SaveData.bin','Backup.bin'}
    for name in z.namelist():
        raw=z.read(name)
        assert len(raw)==979108
        (runtime/'run/save'/name).write_bytes(raw)
        record[name]=hashlib.sha256(raw).hexdigest()
path=runtime/'runtime.json'
data=json.loads(path.read_text())
data['private_continuation_save_sha256']=record
path.write_text(json.dumps(data,indent=2)+'\n')
print('Restored private game-generated continuation save')
