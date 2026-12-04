#!/usr/bin/env python3
"""Whole song -> IMA ADPCM, 22050 Hz mono (see adpcm.h). Usage: enc_adpcm.py song.ogg out.adp"""
import subprocess, sys, array
STEP=[7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,50,55,60,66,73,80,88,97,107,118,130,143,157,173,190,209,230,253,279,307,337,371,408,449,494,544,598,658,724,796,876,963,1060,1166,1282,1411,1552,1707,1878,2066,2272,2499,2749,3024,3327,3660,4026,4428,4871,5358,5894,6484,7132,7845,8630,9493,10442,11487,12635,13899,15289,16818,18500,20350,22385,24623,27086,29794,32767]
ADJ=[-1,-1,-1,-1,2,4,6,8]
def encode(pcm):
    pred=idx=0; out=bytearray((len(pcm)+3)//4*2)
    for n,x in enumerate(pcm):
        s=STEP[idx]; diff=x-pred; c=0
        if diff<0: c=8; diff=-diff
        d=s>>3
        for bit,v in ((4,s),(2,s>>1),(1,s>>2)):
            if diff>=v: c|=bit; diff-=v; d+=v
        pred=max(-32768,min(32767,pred-d if c&8 else pred+d))
        idx=max(0,min(88,idx+ADJ[c&7]))
        out[n>>1]|=c<<(4*(n&1))
    return bytes(out)
raw=subprocess.run(["ffmpeg","-v","error","-i",sys.argv[1],"-ac","1","-ar","22050","-f","s16le","-"],capture_output=True,check=True).stdout
open(sys.argv[2],"wb").write(encode(array.array("h",raw)))
