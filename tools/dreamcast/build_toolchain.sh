#!/usr/bin/env bash
# Builds the Dreamcast SH4 toolchain (sh-elf gcc 13.2.0 + newlib, KallistiOS patches) when gnu.org and
# sourceware.org are NOT reachable (sandbox). Sources come from GitHub mirrors and Ubuntu deb-src.
# Takes about 1 to 1.5 hours on 2 cores. Result: $PREFIX/bin/sh-elf-gcc.
# Usage: KOS=/path/to/KallistiOS(v2.2.2) PREFIX=/opt/toolchains/dc/sh-elf bash build_toolchain.sh
set -euo pipefail
KOS=${KOS:?path to a KallistiOS checkout (git clone --branch v2.2.2 https://github.com/KallistiOS/kallistios)}
PREFIX=${PREFIX:-/opt/toolchains/dc/sh-elf}
W=${WORK:-/tmp/dc/src}; J=${JOBS:-$(nproc)}
P=$KOS/utils/dc-chain/patches
mkdir -p "$W" "$PREFIX"; cd "$W"
apt-get install -y -q libgmp-dev libmpfr-dev libmpc-dev libisl-dev texinfo flex bison gawk >/dev/null
# sources
[ -d binutils-2.42 ] || { sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/ubuntu.sources; apt-get update -q >/dev/null
  apt-get source --download-only binutils >/dev/null 2>&1 || true; tar xf binutils_2.42.orig.tar.xz; }
[ -d gcc ] || git clone -q --depth 1 --branch releases/gcc-13.2.0 https://github.com/gcc-mirror/gcc gcc
[ -d newlib ] || git clone -q --depth 1 --branch newlib-4.3.0 https://github.com/mirror/newlib-cygwin newlib
# KOS patches (same as dc-chain)
if [ ! -f .patched ]; then
  cp "$KOS/kernel/arch/dreamcast/kernel/startup.S" gcc/libgcc/config/sh/crt1.S
  cp "$P/gcc/gthr-kos.h" "$P/gcc/fake-kos.S" gcc/libgcc/config/sh/
  patch -N -d gcc -p1 -i "$P/gcc-13.2.0-kos.diff"
  cp "$KOS/include/sys/lock.h" newlib/newlib/libc/sys/sh/sys
  patch -N -d newlib -p1 -i "$P/newlib-4.3.0.20230120-kos.diff" || true
  touch .patched
fi
export PATH=$PREFIX/bin:$PATH
CPU="--with-multilib-list=m4-single-only,m4-single --with-endian=little --with-cpu=m4-single"
T=sh-elf
b() { mkdir -p "build-$1"; cd "build-$1"; }
[ -f "$PREFIX/bin/$T-as" ] || { (b binutils; ../binutils-2.42/configure --target=$T --prefix=$PREFIX --disable-werror --disable-nls CFLAGS="-O2 -std=gnu17"; make -j$J; make install); }
[ -f "$PREFIX/bin/$T-gcc" ] || { (b gcc1; ../gcc/configure --target=$T --prefix=$PREFIX --with-gnu-as --with-gnu-ld --without-headers --with-newlib --enable-languages=c --disable-libssp --disable-nls --enable-checking=release $CPU MAKEINFO=missing CFLAGS="-O2 -std=gnu17"; make -j$J; make install); }
[ -f "$PREFIX/$T/lib/libc.a" ] || { (b newlib; ../newlib/configure --disable-newlib-supplied-syscalls --target=$T --prefix=$PREFIX $CPU --enable-newlib-io-c99-formats CC_FOR_TARGET=$T-gcc; make -j$J; make install); }
NI=$PREFIX/$T/include; mkdir -p $NI/sys
cp "$KOS/include/pthread.h" $NI; cp "$KOS/include/sys/_pthreadtypes.h" "$KOS/include/sys/_pthread.h" "$KOS/include/sys/sched.h" $NI/sys
ln -nsf "$KOS/include/kos" $NI; ln -nsf "$KOS/kernel/arch/dreamcast/include/arch" $NI
[ -f "$PREFIX/bin/$T-g++" ] || { (b gcc2; ../gcc/configure --target=$T --prefix=$PREFIX --with-gnu-as --with-gnu-ld --with-newlib --disable-libssp --enable-threads=kos --enable-languages=c,c++ --disable-nls --enable-checking=release $CPU MAKEINFO=missing CFLAGS="-O2 -std=gnu17"; make -j$J; make install); }
echo "done: $PREFIX/bin/$T-gcc"
