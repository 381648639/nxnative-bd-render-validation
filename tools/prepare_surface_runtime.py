"""Apply the same offline encounter gates used by the iOS prototype."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

source,config,runtime=map(Path,sys.argv[1:4])
data=json.loads((runtime/'runtime.json').read_text())
patched=runtime/data['patched']
subprocess.run([sys.executable,str(config/'tools/apply_surface_guest.py'),str(source),str(patched)],check=True)
data['env'].update(DM_SURFACE_ENCOUNTERS='route205',DM_FPS_TARGET='30',DM_OPMODE='0',
    DM_SCREEN_RESOLUTION='960x540',DM_SHADOW_QUALITY='balanced',
    DM_NVN_SHOT_OUT='1920x1080',DM_PRESENT_HZ='60',DM_PRESENT_LINK='0',
    DM_PIPELINE_CACHE='off',DM_WATCH_STALL='90')
data['surface_sources']={
    'source_sha256':{p:hashlib.sha256((source/p).read_bytes()).hexdigest() for p in ('dm/host/hle_bd_surface.c','dm/host/dm.h')},
    'guest_patch':json.loads((patched/'surface-guest-patch.json').read_text()),
    'scope':'Route 205 ordinary grass prototype; requires inspection, contact, return, transition and mode-off tests',
}
(runtime/'runtime.json').write_text(json.dumps(data,indent=2)+'\n')
print('Surface runtime prepared; no modified game assets are published')
