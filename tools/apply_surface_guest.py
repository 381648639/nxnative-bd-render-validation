"""Add offline, exact-build encounter gates to an already rewritten module.

Two audited call sites enter a host callback instead of calling their original
function; disabled mode calls the original through its unchanged entry point.
Lifecycle observations preserve and execute their original instruction.
All code is emitted before packaging; no executable memory is written at runtime.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

p=argparse.ArgumentParser()
p.add_argument('source',type=Path)
p.add_argument('patched',type=Path)
a=p.parse_args()
sys.path.insert(0,str(a.source/'dm/tools'))
from nso_asm import B, STP_PRE, LDP_POST, MRS_TPIDRRO, ADRP, LDRX, ADDR, BLR

root=a.patched
fix=root/'main.fixups.tsv'
header=dict(line[2:].split('\t',1) for line in fix.read_text().splitlines() if line.startswith('# '))
assert header['BUILD_ID']=='94ceae325c205c4b9d6f7235552f28fd'
assert 'SURFACE_ENCOUNTERS' not in header
key_page=int(header['KEY_PAGE_OFF'],16)
assert key_page&0xfff==0
image_path=root/'main.patched.bin'
image=bytearray(image_path.read_bytes())
# iOS's embedded __TEXT section rounds the same rewritten module to 16 KiB.
# Normalize only its verified zero linker tail so both platforms emit the exact
# same gate addresses and bytes, rather than merely equivalent trampolines.
canonical_size=85175008
if len(image)==(canonical_size+0x3fff)&~0x3fff:
    assert not any(image[canonical_size:]), 'Unexpected nonzero linker padding'
    del image[canonical_size:]
assert len(image)==canonical_size
before=hashlib.sha256(image).hexdigest()
assert before=='fa484b7b72cd9935c92837598c3a8ae12ac648aae5ec99f7ba1eeed426cbaf2c', 'Unrecognized rewritten main image'
original_size=len(image)
gates=[]
records=[]
sites=[
    (0x179aa60,0,'ac0a0094','call','field-control encounter update'),
    (0x179d978,1,'ce550894','call','ordinary encounter sampler with surface ownership'),
    (0x179f330,2,'f85fbca9','observe','hide surface symbols before any battle'),
    (0x1798cc0,3,'fc6fbaa9','observe','clear symbols on scene or zone change'),
    (0x2c3c0b0,4,'ffc301d1','observe','read native encounter outcome before returning to the field'),
]
assert all(o<int(header['TEXT_END'],16) for o,_,_,_,_ in sites)
def emit(word):image.extend(struct.pack('<I',word&0xffffffff))
for off,param,original,kind,why in sites:
    assert image[off:off+4].hex()==original, (hex(off),image[off:off+4].hex())
    while len(image)%16:emit(0xd503201f)
    start=len(image)
    emit(STP_PRE(29,30,31,-16))
    emit(MRS_TPIDRRO(30))
    # The loader fixes each key-page entry to the real pthread slot byte offset.
    emit(ADRP(29,len(image),key_page))
    emit(LDRX(29,29,3))
    emit(ADDR(30,30,29))
    emit(LDRX(30,30))
    emit(LDRX(29,31))
    emit(BLR(30))
    ret=len(image)
    emit(LDP_POST(29,30,31,16))
    if kind=='observe':
        emit(int.from_bytes(bytes.fromhex(original),'little'))
        emit(B(len(image),off+4))
    else:
        emit(0xd65f03c0)
    branch=B(off,start)|(0x80000000 if kind=='call' else 0)
    struct.pack_into('<I',image,off,branch)
    gates.append(f'{ret:#x}\tobs\t{36|(param<<8)}\t{off:#x}\n')
    records.append(dict(offset=hex(off),gate=hex(start),param=param,kind=kind,why=why,original=original))
restored=bytearray(image[:original_size])
for off,param,original,kind,why in sites:restored[off:off+4]=bytes.fromhex(original)
assert hashlib.sha256(restored).hexdigest()==before, 'Unexpected changes outside the audited sites'
image_path.write_bytes(image)
with (root/'main.gates.tsv').open('a') as f:f.writelines(gates)
with fix.open('a') as f:f.write('# SURFACE_ENCOUNTERS\t1\n')
with (root/'main.obs.tsv').open('a') as f:
    for off,param,original,kind,why in sites:f.write(f'{off:#x}\t{36|(param<<8)}\t{int.from_bytes(bytes.fromhex(original),"little"):08x}\t{why}\n')
record=dict(build_id=header['BUILD_ID'],before_sha256=before,after_sha256=hashlib.sha256(image).hexdigest(),original_size=original_size,sites=records)
(root/'surface-guest-patch.json').write_text(json.dumps(record,indent=2)+'\n')
print('Applied offline surface-encounter gates:',image_path,'bytes',len(image))
