#!/usr/bin/env python3
"""Repackages the PC and Mac installers around the runtime of an earlier release.

Use it when only the game code changed (jogo/, main.py) and the Python runtime and the
Panda3D wheels do not need to be downloaded again (build_desktop.py does the full build).

Usage: reempacotar.py PASTA_TRABALHO
  PASTA_TRABALHO/exe     contents of the previous Setup.exe (7z x Setup.exe)
  PASTA_TRABALHO/arm     contents of the previous Apple Silicon .dmg (7z x ...dmg)
  PASTA_TRABALHO/intel   contents of the previous Intel .dmg
Output: the new EXE, MSI and DMG files in dist/, named with the version of build_desktop.py.
Tools: the same as build_desktop.py (nsis, wixl, genisoimage, mingw-w64 is not needed here).
"""
import os, shutil, subprocess, sys

PASTA = os.path.abspath(sys.argv[1])
sys.argv = [sys.argv[0], PASTA]                      # build_desktop reads its work folder from here
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_desktop as bd                           # noqa: E402


def trocar_codigo(app):
    """Replaces the game code in an `app` folder; keeps everything else of the runtime."""
    shutil.rmtree(f"{app}/jogo", ignore_errors=True)
    shutil.copytree(f"{bd.RAIZ}/jogo", f"{app}/jogo", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(f"{bd.RAIZ}/main.py", app)


def windows():
    d = f"{bd.OBRA}/win"
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(f"{PASTA}/exe", d, symlinks=True)
    for lixo in ("$PLUGINSDIR", "Desinstalar.exe"):  # made by NSIS, not part of the stage
        p = os.path.join(d, lixo)
        shutil.rmtree(p) if os.path.isdir(p) else os.path.exists(p) and os.remove(p)
    trocar_codigo(f"{d}/app")
    shutil.copy(f"{bd.AQUI}/LEIAME.txt", d)
    bd.run("makensis", "-V2", f"-DSTAGE={d}", f"-DOUT={bd.DIST}", f"{bd.AQUI}/instalador.nsi")
    bd.msi(d)


def mac(origem, nome):
    disco = f"{bd.OBRA}/disco-{origem}"
    shutil.rmtree(disco, ignore_errors=True)
    shutil.copytree(f"{PASTA}/{origem}", disco, symlinks=True)
    c = f"{disco}/BAJA CHALLENGE.app/Contents"
    trocar_codigo(f"{c}/Resources/app")
    shutil.copy(f"{bd.AQUI}/Info.plist", c)
    shutil.copy(f"{bd.AQUI}/LEIAME.txt", disco)
    link = f"{disco}/Applications"
    if os.path.lexists(link):
        os.remove(link)
    os.symlink("/Applications", link)
    iso = f"{bd.OBRA}/{origem}.iso"
    bd.run("genisoimage", "-quiet", "-V", "BAJA CHALLENGE", "-D", "-l", "-R", "-apple", "-o", iso, disco)
    sys.path.insert(0, bd.AQUI)
    from udzo import converter
    converter(iso, f"{bd.DIST}/BajaChallenge-{bd.VER}-macOS-{nome}.dmg")


if __name__ == "__main__":
    os.makedirs(bd.OBRA, exist_ok=True)
    os.makedirs(bd.DIST, exist_ok=True)
    windows()
    mac("arm", "AppleSilicon")
    mac("intel", "Intel")
