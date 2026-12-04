# usage (from consoles/n64): python3 mktest.py build/baja.elf build/emu-test.z64
# Emulator-only ROM: tiny own boot (no IPL3) that DMAs the game to RAM, then the same payload + music as the real ROM.
import struct, subprocess, sys
elf, out = sys.argv[1], sys.argv[2]
subprocess.run(["mips-linux-gnu-objcopy","-O","binary",elf,"build/p.bin"],check=True)
code=[0x3C08A460,0x24090400,0xAD090000,0x3C091000,0x35291000,0xAD090004,0x3C0A000F,0x354AFFFF,0xAD0A000C,
      0x8D0B0010,0x316B0003,0x1560FFFD,0x00000000,0x3C0C8000,0x358C0400,0x01800008,0x00000000]
hdr=bytearray(0x40); hdr[0:4]=bytes.fromhex("80371240"); hdr[8:12]=struct.pack(">I",0x80000400); hdr[0x20:0x20+14]=b"BAJA CHALLENGE"
boot=hdr+b"".join(struct.pack(">I",c) for c in code); boot+=bytes(0x1000-len(boot))
p=open("build/p.bin","rb").read()
rom=bytearray(boot+p); rom+=bytes(0x200000-len(rom)) if len(rom)<0x200000 else b""
# music: same offsets as the real ROM (+0x1000 header)
off=0x200000
for n in ("menu","dunas","mata","canion","cidade","apocalipse","intro"):
    d=open(f"build/musica_{n}.adp","rb").read()
    pos=0x1000+off; rom+=bytes(max(0,pos-len(rom))); rom[pos:pos+len(d)]=d; off+=(len(d)+15)//16*16
d=open("build/intro.vq","rb").read(); pos=0x1000+off; rom+=bytes(max(0,pos-len(rom))); rom[pos:pos+len(d)]=d
rom+=bytes(max(0,12*1024*1024+0x1000-len(rom))); open(out,"wb").write(rom)
