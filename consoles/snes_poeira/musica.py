"""Original 6.4 s chiptune loop (composed for this game) + BRR / SPU-ADPCM encoders."""
RATE=8000; STEP=1600   # 0.2 s per eighth note
LEAD=[64,67,71,67, 69,67,64,0, 62,66,69,66, 71,69,66,0, 64,67,71,76, 74,71,67,0, 72,71,69,66, 64,0,64,0]
BASS=[40,40,38,38,40,43,45,47]   # one per 4 steps
def pcm(total):
    out=[]; hz=lambda n:440*2**((n-69)/12)
    for i in range(total):
        s=(i//STEP)%32; t=(i%STEP)/STEP; v=0
        if LEAD[s]: v+= (1 if (i*hz(LEAD[s])/RATE)%1<0.25 else -1)*int(9000*(1-0.6*t))
        ph=(i*hz(BASS[s//4])/RATE)%1
        v+=int((abs(ph-0.5)*4-1)*9000*(1 if (i%(STEP))<1300 else 0))
        out.append(v)
    return out
def adpcm(samples,n):
    """filter-0 blocks: list of (shift_amount, nibbles)"""
    for o in range(0,len(samples),n):
        b=samples[o:o+n]; b+= [0]*(n-len(b))
        peak=max(1,max(map(abs,b))); sh=0
        while (7<<sh)<peak and sh<12: sh+=1
        yield sh,[max(-8,min(7,round(v/(1<<sh))))&15 for v in b]
def brr():
    blocks=list(adpcm(pcm(32*STEP),16)); o=bytearray()
    for k,(sh,nb) in enumerate(blocks):
        o.append(((sh+1)<<4)|(3 if k==len(blocks)-1 else 2))
        o+=bytes((nb[i]<<4)|nb[i+1] for i in range(0,16,2))
    return bytes(o)
def spu():
    total=(32*STEP//28)*28
    blocks=list(adpcm(pcm(total),28)); o=bytearray()
    for k,(sh,nb) in enumerate(blocks):
        o.append(12-sh); o.append(4 if k==0 else 3 if k==len(blocks)-1 else 2)
        o+=bytes(nb[i]|(nb[i+1]<<4) for i in range(0,28,2))
    return bytes(o)
