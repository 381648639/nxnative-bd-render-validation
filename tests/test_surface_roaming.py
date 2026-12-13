"""Exercise actual production wander code against synthetic field boundaries."""
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1]).resolve()
test = r'''
#include "bd_roam.h"
#include "bd_density.h"
#include "bd_cry.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static int blocked;
static int bounded(void *ctx,bd_vec3 from,bd_vec3 *to) {
    (void)ctx;(void)from;
    return !blocked && fabsf(to->x)<2 && fabsf(to->z)<2;
}
static bd_roam crowd[6];
static int crowded(void *ctx,bd_vec3 from,bd_vec3 *to) {
    int self=*(int *)ctx;
    float length=sqrtf(bd_roam_distance2(from,*to));
    float dx=length>0 ? (to->x-from.x)/length : 0;
    float dz=length>0 ? (to->z-from.z)/length : 0;
    int steps=(int)ceilf(length/.2f);if(steps<1)steps=1;
    for(int k=1;k<=steps;k++) {
        float t=(float)k/steps;
        bd_vec3 p={from.x+(to->x-from.x)*t,0,from.z+(to->z-from.z)*t};
        if(p.x-fabsf(dz)*.24f<-.5f || p.x+fabsf(dz)*.24f>1.5f ||
           p.z-fabsf(dx)*.24f<-.5f || p.z+fabsf(dx)*.24f>4.5f)return 0;
        if(bd_roam_distance2(p,(bd_vec3){0,0,2})<1.44f)return 0;
        for(int j=0;j<6;j++)if(j!=self && bd_roam_distance2(p,crowd[j].position)<.81f)return 0;
    }
    return 1;
}
static void narrow_grass(void) {
    bd_vec3 starts[]={{0,0,0},{0,0,4},{1,0,1},{1,0,3},{1,0,0},{1,0,4}};
    for(unsigned seed=1;seed<=16;seed++) {
        memset(crowd,0,sizeof crowd);
        for(int j=0;j<6;j++) {
            crowd[j].position=crowd[j].home=starts[j];
            crowd[j].rng=seed*654431u+(unsigned)j*1931u;
        }
        for(int frame=0;frame<30*90;frame++)for(int j=0;j<6;j++)
            bd_roam_tick(&crowd[j],1.0f/30,crowded,&j);
        for(int j=0;j<6;j++)assert(crowd[j].moves>0);
    }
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
static void density(void) {
    bd_density_sample sample={0};
    int limit=BD_AUTO_START, ceiling=BD_AUTO_MAX;
    limit=bd_density_step(&sample,20,2,limit,&ceiling);
    assert(limit==2);
    limit=bd_density_step(&sample,30,2,limit,&ceiling);
    assert(limit==2);
    for (int i=0;i<4;i++) limit=bd_density_step(&sample,30,2,limit,&ceiling);
    assert(limit==3 && ceiling==6);
    // Smaller grass patches cannot trigger a probe beyond capacity.
    for (int i=0;i<5;i++) limit=bd_density_step(&sample,30,2,limit,&ceiling);
    assert(limit==3);
    for (int i=0;i<2;i++) limit=bd_density_step(&sample,20,3,limit,&ceiling);
    assert(limit==2 && ceiling==2);
    for (int i=0;i<10;i++) limit=bd_density_step(&sample,30,2,limit,&ceiling);
    assert(limit==2);
    for (int i=0;i<8;i++) limit=bd_density_step(&sample,20,limit,limit,&ceiling);
    assert(limit==1 && ceiling==1);

    sample=(bd_density_sample){0};
    uint64_t ns=1, frame=100;
    assert(!bd_density_fps(&sample,ns,frame,2));
    for(int i=0;i<4;i++) {
        ns+=500000000ull;
        frame+=10;
        assert(bd_density_fps(&sample,ns,frame,2)==(i<3?0:20));
    }
    // A population change, loading, and time away invalidate partial windows.
    sample.slow_windows=1;
    assert(!bd_density_fps(&sample,ns+500000000ull,frame+10,1));
    assert(!sample.slow_windows && sample.count==1);
    assert(!bd_density_fps(&sample,ns+1000000000ull,frame+20,0));
    assert(!sample.count);
    assert(!bd_density_fps(&sample,ns+2000000000ull,frame+50,2));
    sample.fast_windows=4;
    assert(!bd_density_fps(&sample,ns+5000000000ull,frame+100,2));
    assert(!sample.fast_windows);
}
static int two_grass_patches(int x, int z, int level) {
    return level == 4 && z >= 0 && z <= 2 &&
           ((x >= 0 && x <= 4) || (x >= 6 && x <= 8));
}
static void cries(void) {
    static bd_cry_map map;
    int first = bd_cry_patch(&map,0,0,4,1);
    assert(first > 0);
    assert(!bd_cry_patch(&map,4,2,4,1)); // Wait for connectivity discovery.
    bd_cry_expand(&map,two_grass_patches,100);
    assert(bd_cry_patch(&map,4,2,4,1) == first);
    int second = bd_cry_patch(&map,7,1,4,1);
    assert(second > 0 && second != first);
    assert(bd_cry_first(&map,first,77));
    assert(!bd_cry_first(&map,first,77));
    assert(bd_cry_first(&map,first,402));
    assert(bd_cry_first(&map,second,77));
    bd_cry_rearm(&map,first,77);
    assert(bd_cry_first(&map,first,77));
    assert(!bd_cry_first(&map,first,402));
    assert(!bd_cry_first(&map,second,77));
}
int main(void) {
    bd_roam r=run(30); run(60); run(2);
    narrow_grass();
    density();
    cries();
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
    puts("PASS: 2/30/60 fps, six-symbol narrow grass, obstacle and pause bounds, adaptive density");
}
'''
with tempfile.TemporaryDirectory() as folder:
    folder=Path(folder)
    (folder/'test.c').write_text(test)
    subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined','-I',str(source/'dm/host'),
                    str(folder/'test.c'),'-lm','-o',str(folder/'test')],check=True)
    subprocess.run([str(folder/'test')],check=True)
