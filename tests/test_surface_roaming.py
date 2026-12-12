"""Exercise actual production wander code against synthetic field boundaries."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1]).resolve()
test = r'''
#include "bd_roam.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static int blocked;
static int bounded(void *ctx,bd_vec3 from,bd_vec3 *to) {
    (void)ctx;(void)from;
    return !blocked && fabsf(to->x)<2 && fabsf(to->z)<2;
}
static bd_roam run(int fps) {
    bd_roam r={.rng=12345};
    for (int i=0;i<fps*180;i++) {
        bd_vec3 old=r.position;
        bd_roam_tick(&r,1.0f/fps,bounded,0);
        assert(bd_roam_distance2(old,r.position)<=1.01f/(fps*fps));
        assert(fabsf(r.position.x)<2 && fabsf(r.position.z)<2);
        assert(bd_roam_distance2(r.position,r.home)<=12.25f);
    }
    assert(r.moves>100 && r.blocked>0);
    return r;
}
int main(void) {
    bd_roam r=run(30); run(60); run(2);
    // A menu/background gap cannot teleport or age the FSM.
    bd_roam before=r;
    bd_roam_tick(&r,60,bounded,0); assert(!memcmp(&r,&before,sizeof r));
    bd_roam_tick(&r,NAN,bounded,0); assert(!memcmp(&r,&before,sizeof r));
    bd_roam_tick(&r,0,bounded,0); assert(!memcmp(&r,&before,sizeof r));
    // A newly closed obstacle is rechecked before committing movement.
    blocked=1;r.walking=1;r.target=r.position;r.target.z+=1;
    r.yaw=0;bd_vec3 old=r.position;
    bd_roam_tick(&r,1.0f/30,bounded,0);
    assert(!r.walking && bd_roam_distance2(old,r.position)==0);
    // Frame rate does not change displacement along an unobstructed segment.
    blocked=0;bd_roam a={.walking=1,.speed=.8f,.target={0,0,1.8f}};
    bd_roam b=a;
    for(int i=0;i<30;i++)bd_roam_tick(&a,1.0f/30,bounded,0);
    for(int i=0;i<60;i++)bd_roam_tick(&b,1.0f/60,bounded,0);
    assert(fabsf(a.position.z-.8f)<.001f);
    assert(fabsf(a.position.z-b.position.z)<.001f);
    puts("PASS: 2/30/60 fps wandering, leash, obstacle recheck, pause and timestep bounds");
}
'''
with tempfile.TemporaryDirectory() as folder:
    folder=Path(folder)
    (folder/'test.c').write_text(test)
    subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined','-I',str(source/'dm/host'),
                    str(folder/'test.c'),'-lm','-o',str(folder/'test')],check=True)
    subprocess.run([str(folder/'test')],check=True)
