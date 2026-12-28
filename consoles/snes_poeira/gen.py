#!/usr/bin/env python3
"""Original art and maps for 'Poeira e Pulo' (writes data.bin + data.inc)."""
import struct, sys
sys.path.insert(0,'.')
import musica
P = lambda *c: b''.join(struct.pack('<H', (r>>3)|(g>>3)<<5|(b>>3)<<10) for r,g,b in c)
# 1 sky/black 2 sand 3 dark sand 4 grass 5 wood 6 white 7 red 8 asphalt 9 yellow
BGPAL = P((110,180,240),(20,20,30),(220,170,90),(160,110,60),(90,150,60),(120,80,45),(250,250,250),(200,50,40),(90,90,95),(250,210,40))+bytes(12)
OBPAL = P((0,0,0),(20,20,30),(240,190,150),(30,150,160),(250,250,250),(220,60,40),(120,70,160),(250,210,40),(80,80,90))+bytes(14)
def tile(px):  # 8x8 indices -> SNES 4bpp
    o=bytearray()
    for a in (0,2):
        for y in range(8):
            for p in (a,a+1):
                o.append(sum(((px[y][x]>>p)&1)<<(7-x) for x in range(8)))
    return bytes(o)
solid=lambda c:[[c]*8 for _ in range(8)]
def art(rows): return [[int(ch,16) if ch!='.' else 0 for ch in r] for r in rows]
bg=[solid(0)]
bg.append(art(["44444444","43443444","33333333","22222222","22322222","22222232","22222222","23222222"]))  # 1 ground top
bg.append(art(["22222222","22232222","22222222","23222232","22222222","22223222","22222222","32222222"]))  # 2 ground
bg.append(art(["55555555","56555565","55555555","11111111"]+["........"]*4))                               # 3 plank
bg.append(art(["......19","......19","...99919","..999919","...99919","......19","......19","......19"]))  # 4 flag
bg.append(solid(8))                                                                                        # 5 road
bg.append([[6 if 3<=x<=4 and y<5 else 8 for x in range(8)] for y in range(8)])                             # 6 lane
bg.append(solid(2))                                                                                        # 7 sand
bg.append([[7 if y<4 else 6 for x in range(8)] for y in range(8)])                                         # 8 kerb
FONT={'F':"11111 10000 10000 11110 10000 10000 10000",'A':"01110 10001 10001 11111 10001 10001 10001",'B':"11110 10001 11110 10001 10001 10001 11110",'C':"01111 10000 10000 10000 10000 10000 01111",
'D':"11110 10001 10001 10001 10001 10001 11110",'E':"11111 10000 11110 10000 10000 10000 11111",'G':"01111 10000 10000 10111 10001 10001 01111",
'H':"10001 10001 10001 11111 10001 10001 10001",
'I':"11111 00100 00100 00100 00100 00100 11111",'L':"10000 10000 10000 10000 10000 10000 11111",'M':"10001 11011 10101 10001 10001 10001 10001",
'N':"10001 11001 10101 10011 10001 10001 10001",'O':"01110 10001 10001 10001 10001 10001 01110",'P':"11110 10001 10001 11110 10000 10000 10000",
'R':"11110 10001 10001 11110 10100 10010 10001",'S':"01111 10000 01110 00001 00001 00001 11110",'T':"11111 00100 00100 00100 00100 00100 00100",
'U':"10001 10001 10001 10001 10001 10001 01110",'V':"10001 10001 10001 10001 10001 01010 00100"}
idx={}
for ch,s in FONT.items():
    rows=s.split(); idx[ch]=len(bg)
    bg.append([[ (6 if y>0 and x>0 and x<6 and rows[y-1][x-1]=='1' else 1) for x in range(8)] for y in range(8)])
def blank(w,h,t=0): return [[t]*w for _ in range(h)]
def text(m,y,s):
    x=(32-len(s))//2
    for i,c in enumerate(s):
        if c!=' ': m[y][x+i]=idx[c]
def scr(m): return b''.join(struct.pack('<H',t) for r in m for t in r)
title=blank(32,32); text(title,8,"POEIRA E PULO"); text(title,14,"APERTE START"); text(title,18,"A OU B PULA")
for x in range(32): title[24][x]=1; title[25][x]=2; title[26][x]=2; title[27][x]=2
win=blank(32,32); text(win,11,"VOCE VENCEU"); text(win,15,"APERTE START")
lv=blank(64,32)
pits={15,16,17,30,31,32,44,45,46}
for x in range(64):
    if x not in pits:
        lv[24][x]=1
        for y in range(25,32): lv[y][x]=2
for x0,y,n in ((8,20,4),(20,19,5),(27,16,3),(36,20,4),(50,19,5)):
    for x in range(x0,x0+n): lv[y][x]=3
lv[23][61]=4; lv[22][61]=4; lv[21][61]=4
road=blank(32,32,7)
for y in range(32):
    for x in range(8,24): road[y][x]=5
    road[y][7]=road[y][24]=8
    road[y][13]=road[y][18]=6
# 64x32 map = two 32x32 screens
lvb=scr([r[:32] for r in lv])+scr([r[32:] for r in lv])
col=bytes(1 if t in (1,3) else 0 for r in lv for t in r)
# sprites 16x16
S={}
S['hero']=["................",".....5555.......","....555555......","....22212.......","....222222......","....22222.......",".....333........","....33333.......","...2333332......","...2.3333.2.....",".....3333.......",".....8888.......","....88..88......","....88..88......","...111..111.....","................"]
S['scorp']=["................","................","................",".............66.","............6..6","............6...",".66.........6...","6..6...666666...","6......6666666..",".6....66161666..",".666666666666...","....66666666....","...6.6.6.6.6....","..6..6..6..6....","..6..6..6..6....","................"]
S['car']=["................","....55555555....",".11.55555555.11.",".11555555555511.",".115544444455 1.".replace(' ','1'),"....54444445....","....55555555....","....55577555....","....55577555....","....55555555....",".11.55444455.11.",".11554444445511.",".11555555555511.",".11.55555555.11.","....77....77....","................"]
S['rock']=["................","................",".....88888......","....8884888.....","...888448888....","..88844888888...","..88888888888...",".8888888888888..",".88888888881888.",".88888188888888.",".8888888888888..","..88818888888...","..888888888888..","...1111111111...","................","................"]
ob=bytearray(32*32*2)
for i,k in enumerate(['hero','scorp','car','rock']):
    a=art([(r+'.'*16)[:16] for r in S[k]]); n=i*2
    for ty in range(2):
        for tx in range(2):
            t=n+tx+ty*16
            ob[t*32:t*32+32]=tile([r[tx*8:tx*8+8] for r in a[ty*8:ty*8+8]])
# boss: scorpion art doubled to 32x32 (tiles 8,10,12,14)
big=[r for r in art([(r+'.'*16)[:16] for r in S['scorp']]) for _ in (0,1)]
big=[[c for c in r for _ in (0,1)] for r in big]
for q,(qx,qy) in enumerate([(0,0),(16,0),(0,16),(16,16)]):
    n=8+q*2
    for ty in range(2):
        for tx in range(2):
            t=n+tx+ty*16
            ob[t*32:t*32+32]=tile([r[qx+tx*8:qx+tx*8+8] for r in big[qy+ty*8:qy+ty*8+8]])
arena=blank(32,32); text(arena,5,"O CHEFE"); text(arena,7,"PULE NELE")
for x in range(32):
    arena[24][x]=1
    for y in range(25,28): arena[y][x]=2
# SPC700: write the DSP register table, then idle; dir at $0300, sample at $0400
regs=[(0x6C,0x20),(0x5C,0),(0x0C,0x60),(0x1C,0x60),(0x2C,0),(0x3C,0),(0x2D,0),(0x3D,0),(0x4D,0),(0x5D,3),
      (0,0x50),(1,0x50),(2,0),(3,4),(4,0),(5,0),(7,0x7F),(0x4C,1)]
tb=bytes(v for r in regs for v in r)
prog=bytes([0xCD,0, 0xF5,0x40,0x02,0xC4,0xF2,0x3D, 0xF5,0x40,0x02,0xC4,0xF3,0x3D, 0xC8,len(tb),0xD0,0xF0, 0x2F,0xFE])
spc=prog.ljust(0x40,b'\0')+tb
spc=spc.ljust(0x100,b'\0')+struct.pack('<HH',0x400,0x400)
spc=spc.ljust(0x200,b'\0')+musica.brr()
open('spc.bin','wb').write(spc)
open('audio.inc','w').write(f'spcdata: .incbin "spc.bin"\nspc_len = {len(spc)}\n')
parts=dict(arena=scr(arena),bgpal=BGPAL,obpal=OBPAL,bgt=b''.join(map(tile,bg)),obt=bytes(ob),title=scr(title),win=scr(win),level=lvb,road=scr(road),colmap=col)
with open('data.inc','w') as f:
    for k,v in parts.items():
        open(k+'.bin','wb').write(v)
        f.write(f'{k}: .incbin "{k}.bin"\n{k}_len = {len(v)}\n')
