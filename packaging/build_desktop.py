#!/usr/bin/env python3
"""Builds the BAJA CHALLENGE EXE (NSIS), MSI (wixl) and DMGs from Linux.

Usage: build_desktop.py PASTA_DOWNLOADS (downloads folder)
  PASTA_DOWNLOADS/py      CPython 3.12 "install_only_stripped" (python-build-standalone)
  PASTA_DOWNLOADS/win     wheels win_amd64
  PASTA_DOWNLOADS/arm     wheels macOS arm64
  PASTA_DOWNLOADS/x64     wheels macOS x86_64
Tools: mingw-w64, nsis, wixl, genisoimage, zig (pip ziglang), Pillow.
"""
import glob, os, shutil, subprocess, sys, tarfile, uuid, zipfile
from xml.sax.saxutils import quoteattr

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
DL = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath("downloads")
OBRA = os.path.join(DL, "obra")
DIST = os.path.join(RAIZ, "dist")
VER = "1.5.1"
# Panda3D components the game does not use (video, FMOD, DirectX 9, OpenCV etc.)
SEM_USO = ("avcodec", "avformat", "avutil", "swscale", "swresample", "libp3ffmpeg", "libp3assimp",
           "fmodex", "libfmodex", "libp3fmod", "libpandadx9", "d3dx9", "cgd3d9", "libopencv",
           "libp3vision", "vision.", "libp3rocket", "librocket", "rocket.", "libp3vrpn", "vrpn.")
DESCARTAR = ("deploy_libs", "panda3d_tools", "pandac", "pip", "tkinter", "idlelib", "ensurepip", "turtledemo", "test", "tests", "__pycache__")


def run(*a):
    subprocess.run(a, check=True)


def montar(destino, alvo_py, rodas, sitio):
    shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino)
    tgz = glob.glob(f"{DL}/py/*{alvo_py}*.tar.gz")[0]
    with tarfile.open(tgz) as t:
        t.extractall(destino, filter="tar")
    os.rename(f"{destino}/python", f"{destino}/runtime")
    sp = f"{destino}/runtime/{sitio}"
    for roda in glob.glob(f"{DL}/{rodas}/*.whl"):
        if os.path.basename(roda).lower().startswith("cython"):
            continue
        with zipfile.ZipFile(roda) as z:
            z.extractall(sp)
    for base, pastas, arquivos in os.walk(f"{destino}/runtime"):
        for p in list(pastas):
            if p in DESCARTAR or p in ("tcl", "include"):
                shutil.rmtree(os.path.join(base, p))
                pastas.remove(p)
        for a in arquivos:
            if a.endswith((".pyi", ".pdb", ".lib", ".a")) or a.startswith(("_tkinter", "tcl8", "tk8", "libtcl", "libtk")):
                os.remove(os.path.join(base, a))
    for a in os.listdir(f"{sp}/panda3d"):
        if a.lower().startswith(SEM_USO):
            os.remove(f"{sp}/panda3d/{a}")
    app = f"{destino}/app"
    shutil.copytree(f"{RAIZ}/jogo", f"{app}/jogo", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(f"{RAIZ}/main.py", app)
    with open(f"{app}/instalado.txt", "w") as f:
        f.write("Os sons e o log ficam na pasta de dados do usuario.\n")
    shutil.copy(f"{RAIZ}/LICENSE", destino)


def windows():
    d = f"{OBRA}/win"
    montar(d, "windows-msvc", "win", "Lib/site-packages")
    rc = f"{OBRA}/icone.rc"
    open(rc, "w").write(f'1 ICON "{OBRA}/icone.ico"\n')
    run("x86_64-w64-mingw32-windres", rc, f"{OBRA}/icone.o")
    run("x86_64-w64-mingw32-gcc", "-O2", "-municode", "-mwindows", f"{AQUI}/launcher_win.c",
        f"{OBRA}/icone.o", "-o", f"{d}/BajaChallenge.exe", "-s")
    shutil.copy(f"{OBRA}/icone.ico", d)
    shutil.copy(f"{AQUI}/LEIAME.txt", d)
    run("makensis", "-V2", f"-DSTAGE={d}", f"-DOUT={DIST}", f"{AQUI}/instalador.nsi")
    msi(d)


def msi(d):
    contador = [0]
    refs = []

    def pasta(caminho):
        xml = []
        for nome in sorted(os.listdir(caminho)):
            p = os.path.join(caminho, nome)
            contador[0] += 1
            n = contador[0]
            if os.path.isdir(p):
                xml.append(f'<Directory Id="d{n}" Name={quoteattr(nome)}>{pasta(p)}</Directory>')
            else:
                g = str(uuid.uuid5(uuid.NAMESPACE_URL, "bajachallenge/" + os.path.relpath(p, d))).upper()
                refs.append(f'<ComponentRef Id="c{n}"/>')
                atalho = ""
                if os.path.relpath(p, d) == "BajaChallenge.exe":
                    atalho = ('<Shortcut Id="atalho" Directory="ProgramMenuFolder" Name="BAJA CHALLENGE" '
                              'WorkingDirectory="INSTALLDIR" Icon="icone.ico" Advertise="yes"/>')
                xml.append(f'<Component Id="c{n}" Guid="{g}" Win64="yes"><File Id="f{n}" KeyPath="yes" '
                           f'Name={quoteattr(nome)} Source={quoteattr(p)}>{atalho}</File></Component>')
        return "".join(xml)

    arvore = pasta(d)
    wxs = f"""<?xml version="1.0" encoding="utf-8"?>
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
<Product Id="*" Name="BAJA CHALLENGE" Language="1046" Codepage="1252" Version="{VER}" Manufacturer="Andre Bismara"
 UpgradeCode="8F1B6C52-6C0E-4B7C-9A55-2D0B7E4A91C3">
<Package InstallerVersion="500" Compressed="yes" InstallScope="perMachine"/>
<MajorUpgrade DowngradeErrorMessage="Uma versao mais nova ja esta instalada."/>
<Media Id="1" Cabinet="bajachallenge.cab" EmbedCab="yes"/>
<Icon Id="icone.ico" SourceFile="{d}/icone.ico"/>
<Property Id="ARPPRODUCTICON" Value="icone.ico"/>
<Directory Id="TARGETDIR" Name="SourceDir">
<Directory Id="ProgramFiles64Folder"><Directory Id="INSTALLDIR" Name="BAJA CHALLENGE">{arvore}</Directory></Directory>
<Directory Id="ProgramMenuFolder"/>
</Directory>
<Feature Id="Jogo" Level="1">{"".join(refs)}</Feature>
</Product></Wix>"""
    open(f"{OBRA}/bajachallenge.wxs", "w").write(wxs)
    run("wixl", "--arch", "x64", "-o", f"{DIST}/BajaChallenge-{VER}-x64.msi", f"{OBRA}/bajachallenge.wxs")


def enxugar(pasta, arch):
    """Strips from universal libraries the architecture the DMG does not use."""
    for base, _, arquivos in os.walk(pasta):
        for a in arquivos:
            p = os.path.join(base, a)
            if os.path.islink(p):
                continue
            with open(p, "rb") as f:
                universal = f.read(4) in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf")
            if universal:
                modo = os.stat(p).st_mode
                info = subprocess.check_output(["llvm-lipo-18", "-archs", p], text=True).split()
                if arch not in info:  # e.g. libCg, which has no arm64 slice and is unused there
                    os.remove(p)
                    continue
                run("llvm-lipo-18", p, "-thin", arch, "-output", p + ".fino")
                os.replace(p + ".fino", p)
                os.chmod(p, modo)


def mac(rodas, alvo_py, zig, nome):
    d = f"{OBRA}/mac-{rodas}"
    montar(d, alvo_py, rodas, "lib/python3.12/site-packages")
    enxugar(d, "arm64" if rodas == "arm" else "x86_64")
    disco = f"{OBRA}/disco-{rodas}"
    shutil.rmtree(disco, ignore_errors=True)
    c = f"{disco}/BAJA CHALLENGE.app/Contents"
    os.makedirs(f"{c}/MacOS")
    os.makedirs(f"{c}/Resources")
    shutil.move(f"{d}/runtime", f"{c}/Resources/runtime")
    shutil.move(f"{d}/app", f"{c}/Resources/app")
    shutil.copy(f"{d}/LICENSE", f"{c}/Resources")
    shutil.copy(f"{OBRA}/icone.icns", f"{c}/Resources")
    shutil.copy(f"{AQUI}/Info.plist", c)
    run(sys.executable, "-m", "ziglang", "cc", "-target", zig, "-O2", f"{AQUI}/launcher_mac.c",
        "-o", f"{c}/MacOS/BajaChallenge", "-s")
    shutil.copy(f"{AQUI}/LEIAME.txt", disco)
    os.symlink("/Applications", f"{disco}/Applications")
    iso = f"{OBRA}/{rodas}.iso"
    run("genisoimage", "-quiet", "-V", "BAJA CHALLENGE", "-D", "-l", "-R", "-apple", "-o", iso, disco)
    sys.path.insert(0, AQUI)
    from udzo import converter
    converter(iso, f"{DIST}/BajaChallenge-{VER}-macOS-{nome}.dmg")


if __name__ == "__main__":
    os.makedirs(OBRA, exist_ok=True)
    os.makedirs(DIST, exist_ok=True)
    run(sys.executable, f"{AQUI}/icone.py", OBRA)
    windows()
    mac("arm", "aarch64-apple", "aarch64-macos.11.0", "AppleSilicon")
    mac("x64", "x86_64-apple", "x86_64-macos.10.13", "Intel")
