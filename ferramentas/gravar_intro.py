"""Records the 10 s intro from the PC game itself: jogo/intro/q000.jpg.. (20 a second) and intro.ogg
(the start of the dunes song, volume 0 -> 100% -> 0, same fades as the picture).
Run from the repo root under a display: xvfb-run -s "-screen 0 1280x720x24" python3 ferramentas/gravar_intro.py"""
import os, sys, io, shutil, subprocess, random
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
OUT = os.path.join(RAIZ, "jogo", "intro")
FPS, DUR, FADE = 20, 10, 1.5
from panda3d.core import loadPrcFileData, ClockObject, PNMImage
loadPrcFileData("", "audio-library-name null")
from ursina import Ursina, Entity, window, camera
from PIL import Image
random.seed(4)
app = Ursina(title="intro", borderless=False, development_mode=False, size=(1280, 720))
window.fps_counter.enabled = False; window.exit_button.visible = False
from jogo.shader import iluminado
Entity.default_shader = iluminado
from jogo.jogo import Jogo
from jogo.carro import PilotoIA
from jogo.dados import ORDEM_CARROS
os.makedirs(OUT, exist_ok=True)
j = Jogo(RAIZ)
if hasattr(j, "abrir_titulo"): j.abrir_titulo()
j.sel_carro = ORDEM_CARROS.index("onca"); j.sel_pista = 0
j.iniciar_corrida()
j.contagem = 0.01
c = ClockObject.getGlobalClock(); c.setMode(ClockObject.MNonRealTime); c.setFrameRate(FPS)
j.piloto_auto = PilotoIA(j.jogador, 0.9, 0)
def passo():
    app.step()
    for e in j.ui: e.enabled = False
for _ in range(FPS * 4): passo()
for n in range(FPS * DUR):
    passo()
    base.graphicsEngine.renderFrame()
    base.win.saveScreenshot("/tmp/intro_q.png")
    t = n / FPS
    k = max(0.0, min(1.0, t / FADE, (DUR - 1 / FPS - t) / FADE))
    im = Image.open("/tmp/intro_q.png").convert("RGB").resize((640, 360), Image.LANCZOS)
    Image.eval(im, lambda v: int(v * k)).save(f"{OUT}/q{n:03d}.jpg", quality=80)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{RAIZ}/jogo/audio_arquivos/musica_dunas.ogg", "-af",
                f"atrim=start=0.2,asetpts=PTS-STARTPTS,atrim=duration={DUR},afade=t=in:d={FADE},afade=t=out:st={DUR-FADE}:d={FADE}",
                "-c:a", "libvorbis", "-q:a", "5", f"{OUT}/intro.ogg"], check=True)
print("ok", j.jogador.idx)
os._exit(0)
