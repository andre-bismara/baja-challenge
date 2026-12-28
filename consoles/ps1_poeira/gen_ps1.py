#!/usr/bin/env python3
"""Converts the original art/music of ../snes_poeira into assets.h for the PS1 build."""
import os, sys, struct, tempfile, runpy
here=os.path.dirname(os.path.abspath(__file__)); snes=os.path.join(here,'..','snes_poeira')
sys.path.insert(0,snes); sys.dont_write_bytecode=True; os.chdir(tempfile.mkdtemp())
g=runpy.run_path(os.path.join(snes,'gen.py')); import musica
def pal(raw):
    c=[struct.unpack_from('<H',raw,i*2)[0] for i in range(16)]
    return [0]+[v or 0x0421 for v in c[1:]]
def page(tiles,cols):     # 4bpp texture, 128x64 pixels
    t=[[0]*128 for _ in range(64)]
    for i,a in enumerate(tiles):
        ox,oy=(i%cols)*8,(i//cols)*8
        for y in range(8):
            for x in range(8): t[oy+y][ox+x]=a[y][x]
    return [t[y][x]|(t[y][x+1]<<4)|(t[y][x+2]<<8)|(t[y][x+3]<<12) for y in range(64) for x in range(0,128,4)]
def unsnes(b):            # SNES 4bpp tile -> 8x8 indices
    return [[sum(((b[(p//2)*16+y*2+(p&1)]>>(7-x))&1)<<p for p in range(4)) for x in range(8)] for y in range(8)]
ob=g['ob']
sprites=[unsnes(ob[i*32:i*32+32]) for i in range(len(ob)//32)]
maps={k:[v for v in struct.unpack('<%dH'%(len(g['parts'][k])//2),g['parts'][k])] for k in ('title','win','arena','road','level')}
with open(os.path.join(here,'assets.h'),'w') as f:
    def arr(t,n,v): f.write(f'static const {t} {n}[{len(v)}] __attribute__((aligned(4))) = {{{",".join(map(str,v))}}};\n')
    arr('uint16_t','BG_TEX',page(g['bg'],16)); arr('uint16_t','OB_TEX',page(sprites[:64],16))
    arr('uint16_t','BG_CLUT',pal(g['BGPAL'])); arr('uint16_t','OB_CLUT',pal(g['OBPAL']))
    for k,v in maps.items(): arr('uint8_t','MAP_'+k.upper(),v)
    arr('uint8_t','COLMAP',list(g['col']))
    s=musica.spu(); s+=bytes(-len(s)%64); arr('uint8_t','MUSIC',list(s))
