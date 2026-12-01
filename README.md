**🇧🇷 [Português](#português) · 🇺🇸 [English](#english)**

<a id="português"></a>

# BAJA CHALLENGE: Rali de terra 3D

Jogo de corrida off-road em 3D feito em **Python** com o motor
[Ursina](https://www.ursinaengine.org/) (baseado no Panda3D).

![Largada no Cânion Vermelho](docs/corrida.png)

- **3 pistas:** Dunas do Sertão (deserto rápido), Trilha da Mata (estreita e
  travada) e Cânion Vermelho (subidas, descidas e saltos).
- **4 carros diferentes**, cada um com motor, câmbio, peso e dirigibilidade
  próprios:

  | Carro | Tipo | Motor (ficha do jogo) | Ponto forte | Modelo 3D |
  |-------|------|-------|-------------|-----------|
  | Gavião | Cupê clássico | V4 1.6 aspirado | equilibrado e ágil | Lancia Fulvia de rali |
  | Touro | Fastback 1972 | 6 cilindros 2.4 aspirado | maior velocidade final | Datsun 240K GT |
  | Vespa | Compacto outlaw | 2 cilindros preparado | aceleração e curvas | Fiat 500 Outlaw |
  | Lobo | Sedã de rali turbo | 4 cilindros 2.0 turbo | força em média rotação | Evo de rali |

- **Motor gravado:** o som de aceleração vem de uma gravação de um V8, com um
  tom diferente para cada carro, acompanhando a rotação e as trocas de marcha.
  Os demais efeitos (cascalho, derrapagem, vento, turbo, batidas) são gerados
  pelo código.
- **Trilha sonora:** uma música no menu e uma para cada cenário.
- 3 adversários controlados pelo computador, 3 voltas, cronômetro, melhor
  volta, posição, minimapa e 4 câmeras.

![Menu de escolha de carro e pista](docs/menu.png)

## Downloads (versão 1.1.7 para PC, Mac, Android e PlayStation; 1.1.5 para os demais consoles)


| Sistema | Arquivo |
|---|---|
| Windows 64 bits (instalador) | [BajaChallenge-1.1.7-Setup.exe](dist/BajaChallenge-1.1.7-Setup.exe) |
| Windows 64 bits (MSI) | [BajaChallenge-1.1.7-x64.msi](dist/BajaChallenge-1.1.7-x64.msi) |
| macOS Apple Silicon | [BajaChallenge-1.1.7-macOS-AppleSilicon.dmg](dist/BajaChallenge-1.1.7-macOS-AppleSilicon.dmg) |
| macOS Intel | [BajaChallenge-1.1.7-macOS-Intel.dmg](dist/BajaChallenge-1.1.7-macOS-Intel.dmg) |
| Android 7.0 ou superior | [BajaChallenge-1.1.7-Android.apk](dist/BajaChallenge-1.1.7-Android.apk) |
| PlayStation (emulador) | [BajaChallenge-1.1.7-PS1.chd](dist/BajaChallenge-1.1.7-PS1.chd) |
| Mega Drive (emulador) | [BajaChallenge-1.1.5-MegaDrive.md](dist/BajaChallenge-1.1.5-MegaDrive.md) |
| Super Nintendo (emulador) | [BajaChallenge-1.1.5-SNES.sfc](dist/BajaChallenge-1.1.5-SNES.sfc) |
| Neo Geo (.neo) | [BajaChallenge-1.1.5-NeoGeo.neo](dist/BajaChallenge-1.1.5-NeoGeo.neo) |
| Neo Geo (MAME) | [BajaChallenge-1.1.5-NeoGeo-MAME.zip](dist/BajaChallenge-1.1.5-NeoGeo-MAME.zip) |
| Nintendo 64 (emulador) | [BajaChallenge-1.1.7-N64.z64](dist/BajaChallenge-1.1.7-N64.z64) |
| Dreamcast (emulador) | [BajaChallenge-1.1.7-Dreamcast.chd](dist/BajaChallenge-1.1.7-Dreamcast.chd) |
| Game Boy | [BajaChallenge-1.1.5-GameBoy.gb](dist/BajaChallenge-1.1.5-GameBoy.gb) |
| Game Gear | [BajaChallenge-1.1.5-GameGear.gg](dist/BajaChallenge-1.1.5-GameGear.gg) |

Para baixar, abra o arquivo no GitHub e clique em **Download raw file**.
Instruções: [PC e Mac](dist/LEIAME-PC-Mac.txt) · [consoles](dist/LEIAME-Consoles.txt).
Os instaladores de PC e Mac não têm assinatura digital. As versões de console
e Android são adaptações; o código está em [`consoles/`](consoles) e [`android/`](android), e o empacotamento em
[`packaging/`](packaging).

## Novidades da versão 1.1.7 / 1.1.5

Código-fonte de todos os sistemas (PC, Mac, Android e PlayStation em 1.1.7; demais consoles em 1.1.5).

- **Novo nome: Baja Challenge** (antes Baja HD) nas telas, no código e nos comentários.
- **Tela de abertura** em todos os sistemas: nome do jogo, carro girando, "copyright 2026" e "aperte start", com uma das músicas do jogo; Start leva à tela inicial.
- **4 câmeras** (tecla C / Triângulo / Select): traseira, traseira mais perto, dentro do carro (volante que gira, conta-giros e velocímetro) e só a pista, sem carro.
- **Transição suave entre câmeras** (a câmera desliza); nos consoles de 8/16 bits é uma aproximação.
- **Nintendo 64 (novo, 1.1.7):** ROM `.z64` de 8 MB com o mesmo núcleo do PS1 desenhado por software; música do jogo na ROM. Testada no mupen64plus (com boot mínimo de teste); o boot real do libdragon e o console de verdade ainda não foram verificados. Sem som do motor. 
- **Dreamcast (novo, 1.1.7):** disco `.chd` (GD-ROM) feito com KallistiOS 2.2.2 e o mesmo núcleo do PS1; música do jogo no disco. Testado no flycast 2.7 com boot HLE (REIOS) usando `1ST_READ.BIN` sem scramble; com a BIOS real o disco só mostra o menu da BIOS (causa não descoberta) e o console de verdade não foi verificado. Sem som do motor. Todos os binários compilados ficam em [`dist/`](dist/) (com `SHA256SUMS.txt`). Ferramentas para recompilar o Dreamcast (script do toolchain sh-elf, flycast 2.7): [`tools/dreamcast/`](tools/dreamcast/). Compilador e KallistiOS já compilados (evita ~1 h de build): Release [`dreamcast-toolchain-v1`](https://github.com/andre-bismara/baja-challenge/releases/tag/dreamcast-toolchain-v1). A BIOS (`dc_boot.bin`, `dc_flash.bin`) NÃO está no git; anexe ao pedir de novo.
- Limites: nos consoles de 8/16 bits o painel interno é feito de texto/sprites; no SNES, por falta de espaço no banco 0, o painel mostra só o título "RPM" e o volante. Os consoles foram compilados mas não testados em emulador.

## Novidades da versão 1.1.2

Vale para Windows (EXE e MSI), macOS (DMG), Android (APK) e PlayStation (CHD).

- **Carros mais detalhados.** No PC, normais e cores suavizados e brilho de tinta; no PS1 e no
  Android, para-choques, grade, escapamentos, caixas de roda, maçanetas e rodas com raios.
- **Rodas dianteiras sem tremer nas curvas.** No PC o esterço agora é suavizado e as rodas não
  brigam mais com a lataria; no PS1 e no Android a ordem de desenho das rodas deixou de oscilar.
- **Cenário novo:** cactos, bordos (árvore) e pedras feitos a partir dos modelos 3D
  (`ferramentas/converter_props.py`), sorteados ao longo das pistas. No PS1 e no Android são
  versões simplificadas dos mesmos objetos.
- O instalador EXE limpa os arquivos da versão anterior antes de instalar por cima.

## Novidades da versão 1.1.0

- Mais árvores e obstáculos nas três pistas.
- Bater em árvore ou pedra (inclusive de lado) agora para o carro e o faz rodar.
- Menos escorregada para os lados nas curvas, principalmente ao frear ou reduzir.
- Menu de pausa com saída **mono ou estéreo**, volume dos efeitos e volume da música.
- Carros do PS1 e do Android refeitos com modelos limpos.
- Novas versões para **Neo Geo, Game Boy e Game Gear**.

## Versões de console

Cada versão é adaptada aos limites do aparelho: Android e PS1 em 3D com poucos
polígonos; Mega Drive, Super Nintendo e Neo Geo em pseudo-3D com sprites;
Game Boy e Game Gear em pseudo-3D simplificado, com som do próprio chip.

- **Mega Drive:** música e motor são mono; no modo estéreo só os sons de batida
  vão para os lados.
- **Game Boy:** a corrida roda a cerca de 16 quadros por segundo.
- **Super Nintendo:** a imagem pode atualizar a 30 quadros por segundo.
- **Neo Geo:** testado só no MAME com um substituto mínimo de BIOS; não foi
  testado em BIOS original nem em aparelho real. A BIOS não acompanha o jogo.
  A BIOS original exige no cartucho uma rotina de verificação da SNK, que não é
  distribuída aqui: copie-a da sua BIOS com
  `python3 consoles/neogeo/copiar_verificacao.py sp-s2.sp1 BajaChallenge-1.1.5-NeoGeo.neo`.
  No MAME, extraia o ZIP e rode, com a sua `neogeo.zip` na pasta `roms`:
  `mame neogeo bajahd -rompath "roms;pasta_extraida" -hashpath pasta_extraida/hash`.
- **PlayStation:** esta versão compila e a lógica foi testada no computador, mas
  o disco não foi testado em emulador.

Quem tem o APK anterior precisa **desinstalá-lo antes**: a assinatura mudou.

## Versão Android

O APK é uma **adaptação** do jogo, não o original em Python: ele usa a lógica e o
3D em C da versão PlayStation, compilados para WebAssembly e desenhados em
960×720, dentro de um aplicativo Android simples. Tem as 3 pistas, os 4 carros,
3 adversários, 3 voltas, saltos, turbo do Lobo, motor gravado e as músicas
(efeitos mais simples que os do PC). Funciona offline e não pede nenhuma permissão.

**Instalar:** baixe o APK no celular, abra o arquivo e permita a instalação de
apps dessa fonte quando o Android pedir.

| Botão na tela | Ação |
|---|---|
| ◀ ▶ | Virar (no menu: escolher a pista) |
| ▲ ▼ | No menu: escolher o carro |
| ACEL | Acelerar (no menu: começar) |
| FREIO | Frear |
| MÃO | Freio de mão |
| START | Começar / pausar (o botão Voltar do Android também pausa) |
| MENU | Na pausa: voltar ao menu |

Na pausa, ▲ ▼ escolhem a opção, ◀ ▶ ajustam som e volumes e ACEL confirma.

Teclado e controles compatíveis com o navegador do sistema também podem
funcionar. Para compilar: `bash android/build.sh` (dependências no início do
script).

## Requisitos (PC e Mac)

- **Python 3.10, 3.11, 3.12 ou 3.13** (64 bits). Versões muito novas do Python
  podem ainda não ter o Panda3D disponível. Se a instalação falhar, use o 3.12.
- Uma placa de vídeo com OpenGL 3 (praticamente qualquer computador dos últimos
  10 anos).
- Cerca de 200 MB livres para as bibliotecas.

---

## Como rodar no Windows

1. **Instale o Python** pelo site oficial: <https://www.python.org/downloads/windows/>.
   Na primeira tela do instalador, **marque a opção "Add python.exe to PATH"** e
   clique em *Install Now*.
2. **Baixe o jogo**: no GitHub clique em **Code → Download ZIP** e extraia a
   pasta, ou, se você usa Git:
   ```powershell
   git clone https://github.com/andre-bismara/jogo-baja-challenge.git
   ```
3. **Abra o PowerShell dentro da pasta do jogo.** No Explorador de Arquivos, abra
   a pasta `jogo-baja-challenge`, clique na barra de endereço, digite `powershell`
   e aperte Enter.
4. **Crie um ambiente virtual e instale as dependências** (só na primeira vez):
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   Se aparecer um erro dizendo que a execução de scripts está desabilitada,
   rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, responda
   `S` e tente de novo o `activate`.
5. **Jogue:**
   ```powershell
   python main.py
   ```
   Nas próximas vezes basta abrir o PowerShell na pasta e rodar
   `.venv\Scripts\activate` e `python main.py`.

## Como rodar no macOS

1. **Instale o Python** pelo site oficial: <https://www.python.org/downloads/macos/>
   (funciona em Macs Intel e Apple Silicon M1/M2/M3/M4).
2. **Baixe o jogo**: no GitHub clique em **Code → Download ZIP** e extraia, ou
   use o Git no Terminal:
   ```bash
   git clone https://github.com/andre-bismara/jogo-baja-challenge.git
   ```
3. **Abra o Terminal na pasta do jogo** (no Finder, clique com o botão direito na
   pasta → *Novo Terminal na Pasta*, ou use `cd` até ela).
4. **Crie um ambiente virtual e instale as dependências** (só na primeira vez):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
5. **Jogue:**
   ```bash
   python main.py
   ```
   Nas próximas vezes: `source .venv/bin/activate` e `python main.py`.

> Na primeira execução o jogo gera os efeitos sonoros (leva alguns segundos) e os guarda na
> pasta `sons_gerados/`. Se quiser gerar de novo, basta apagar essa pasta.

---

## Controles

| Tecla | Ação |
|-------|------|
| **W** ou **↑** | Acelerar |
| **S** ou **↓** | Frear; parado, engata a ré |
| **A / D** ou **← / →** | Virar |
| **Espaço** | Freio de mão (para fazer o carro escorregar nas curvas) |
| **C** | Trocar a câmera (traseira, mais perto, dentro do carro, só pista) |
| **R** | Voltar o carro para o meio da pista (no fim da corrida: correr de novo) |
| **M** | Liga/desliga o som |
| **N** | Liga/desliga a música |
| **Esc** ou **P** | Pausa: mono/estéreo, volumes, voltar ao menu |
| **Enter** | No menu: começar a corrida. No fim: voltar ao menu |

No menu, use as setas (ou clique nos botões) para escolher carro e pista.
Durante a contagem regressiva dá para acelerar para "esquentar" o motor.

**Dicas:** fora da pista o carro perde aderência e velocidade. Nos saltos,
soltar o acelerador antes da rampa ajuda a pousar alinhado. O câmbio é
automático.

## Estrutura do projeto

```
main.py            # ponto de entrada: python main.py
requirements.txt   # dependências (ursina e numpy)
jogo/
  dados.py         # ficha técnica dos carros e desenho das pistas
  obstaculos.py    # árvores e pedras de cada pista
  pista.py         # traçado, relevo, saltos, malha 3D e cenário
  carro.py         # modelos 3D, física (câmbio, saltos, derrapagem) e piloto da IA
  sons.py          # síntese dos efeitos (pneus, vento, turbo, batidas...)
  modelos/         # carros convertidos
  audio_arquivos/  # motor gravado e músicas
  audio.py         # mixagem em tempo real (pitch e crossfade pelo RPM)
  shader.py        # iluminação simples compatível com Windows e macOS
  jogo.py          # menu, corrida, HUD, minimapa e resultado
```

Quer criar um carro ou uma pista? Edite `jogo/dados.py`: as pistas são só uma
lista de pontos (x, z) em metros mais o relevo, e os carros são uma lista de
números (velocidade, aceleração, aderência, giro do motor, marchas).

## Solução de problemas

- **`pip` não encontra o `panda3d` ou `ursina`:** sua versão do Python pode ser
  nova demais. Instale o Python 3.12 e crie o ambiente virtual de novo.
- **`python` não é reconhecido no Windows:** reinstale o Python marcando
  "Add python.exe to PATH", ou use `py` no lugar de `python`.
- **Sem som:** confira se a tecla **M** não deixou o jogo mudo e se a saída de
  áudio do sistema está correta. Apague a pasta `sons_gerados/` para gerar os
  sons de novo.
- **Jogo lento:** feche outros programas; em notebooks, ligue o carregador
  e use o modo de desempenho da placa de vídeo.

## Licença e créditos

A licença Apache 2.0 (veja `LICENSE`) vale para o **código**. Os modelos e o
áudio têm termos próprios. Os modelos foram simplificados e convertidos para
cada plataforma (as versões convertidas do Datsun seguem a CC BY-SA 4.0). Como
dois modelos são **NC**, o jogo com esses carros é somente para **uso não
comercial**.

| Modelo | Autor | Licença |
|---|---|---|
| [Lancia Fulvia rallye](https://sketchfab.com/3d-models/lancia-fulvia-rallye-5f02ef9e0daf481aba8c8b51216c0a6b) (Gavião) | [Floppy](https://sketchfab.com/fastolfe) | CC BY-NC 4.0 |
| [(FREE) 1972 Datsun 240k GT](https://sketchfab.com/3d-models/free-1972-datsun-240k-gt-b2303a552b444e5b8637fdf5169b41cb) (Touro) | [Karol Miklas](https://sketchfab.com/karolmiklas) | CC BY-SA 4.0 |
| [Fiat 500 x Outlaw](https://sketchfab.com/3d-models/fiat-500-x-outlaw-f412bdec4b494692b9d5d9c03f4178ad) (Vespa) | [Subin](https://sketchfab.com/subink) | CC BY 4.0 |
| [Evo Rally Car](https://sketchfab.com/3d-models/evo-rally-car-9599f1489f71468ba1c057724b0a167b) (Lobo) | [Mateusz Woliński](https://sketchfab.com/jeandiz) | CC BY-NC 4.0 |

Músicas: feitas com o Suno (medievalscherzo625), sujeitas aos termos do plano
usado. Motor: gravação "audi v8 acceleration sound" (freesound_community).
As texturas de céu vêm com o Ursina (licença MIT).

---

<a id="english"></a>

# BAJA CHALLENGE: 3D dirt rally

Off-road 3D racing game written in **Python** with the
[Ursina](https://www.ursinaengine.org/) engine (built on Panda3D).

![Start line at Red Canyon](docs/corrida.png)

- **3 tracks:** Sertão Dunes (fast desert), Forest Trail (narrow and twisty) and
  Red Canyon (climbs, descents and jumps).
- **4 different cars**, each with its own engine, gearbox, weight and handling:

  | Car | Type | Engine (in-game spec) | Strength | 3D model |
  |-----|------|--------|----------|----------|
  | Gavião | Classic coupé | naturally aspirated 1.6 V4 | balanced and agile | Lancia Fulvia rally |
  | Touro | 1972 fastback | naturally aspirated 2.4 six | highest top speed | Datsun 240K GT |
  | Vespa | Outlaw compact | tuned twin | acceleration and cornering | Fiat 500 Outlaw |
  | Lobo | Turbo rally sedan | turbocharged 2.0 four | mid-range power | Evo rally car |

- **Recorded engine:** the acceleration sound comes from a V8 recording, pitched
  differently for each car and following revs and gear shifts. Other effects
  (gravel, skids, wind, turbo, crashes) are generated by the code.
- **Soundtrack:** one track for the menu and one for each scenery.
- 3 computer opponents, 3 laps, timer, best lap, position, minimap and 4 cameras.

![Car and track selection menu](docs/menu.png)

## Downloads (version 1.1.7 for PC, Mac, Android and PlayStation; 1.1.5 for the other consoles)


| System | File |
|---|---|
| Windows 64-bit (installer) | [BajaChallenge-1.1.7-Setup.exe](dist/BajaChallenge-1.1.7-Setup.exe) |
| Windows 64-bit (MSI) | [BajaChallenge-1.1.7-x64.msi](dist/BajaChallenge-1.1.7-x64.msi) |
| macOS Apple Silicon | [BajaChallenge-1.1.7-macOS-AppleSilicon.dmg](dist/BajaChallenge-1.1.7-macOS-AppleSilicon.dmg) |
| macOS Intel | [BajaChallenge-1.1.7-macOS-Intel.dmg](dist/BajaChallenge-1.1.7-macOS-Intel.dmg) |
| Android 7.0 or later | [BajaChallenge-1.1.7-Android.apk](dist/BajaChallenge-1.1.7-Android.apk) |
| PlayStation (emulator) | [BajaChallenge-1.1.7-PS1.chd](dist/BajaChallenge-1.1.7-PS1.chd) |
| Mega Drive (emulator) | [BajaChallenge-1.1.5-MegaDrive.md](dist/BajaChallenge-1.1.5-MegaDrive.md) |
| Super Nintendo (emulator) | [BajaChallenge-1.1.5-SNES.sfc](dist/BajaChallenge-1.1.5-SNES.sfc) |
| Neo Geo (.neo) | [BajaChallenge-1.1.5-NeoGeo.neo](dist/BajaChallenge-1.1.5-NeoGeo.neo) |
| Neo Geo (MAME) | [BajaChallenge-1.1.5-NeoGeo-MAME.zip](dist/BajaChallenge-1.1.5-NeoGeo-MAME.zip) |
| Nintendo 64 (emulator) | [BajaChallenge-1.1.7-N64.z64](dist/BajaChallenge-1.1.7-N64.z64) |
| Dreamcast (emulator) | [BajaChallenge-1.1.7-Dreamcast.chd](dist/BajaChallenge-1.1.7-Dreamcast.chd) |
| Game Boy | [BajaChallenge-1.1.5-GameBoy.gb](dist/BajaChallenge-1.1.5-GameBoy.gb) |
| Game Gear | [BajaChallenge-1.1.5-GameGear.gg](dist/BajaChallenge-1.1.5-GameGear.gg) |

To download, open the file on GitHub and click **Download raw file**.
Instructions (in Portuguese): [PC and Mac](dist/LEIAME-PC-Mac.txt) ·
[consoles](dist/LEIAME-Consoles.txt). The PC and Mac installers are not code
signed. The console and Android versions are adaptations; their code is in
[`consoles/`](consoles) and [`android/`](android), and the packaging scripts are
in [`packaging/`](packaging). The in-game text is in Portuguese.

## What is new in 1.1.7 / 1.1.5

Source for every system (PC, Mac, Android and PlayStation at 1.1.7; other consoles at 1.1.5).

- **New name: Baja Challenge** (formerly Baja HD) on screens, in code and in comments.
- **Start screen** on every system: game name, spinning car, "copyright 2026" and "aperte start", with one of the game's songs; Start goes to the initial screen.
- **4 camera views** (C key / Triangle / Select): rear, rear closer, inside the car (turning wheel, RPM and speedometer) and track only with no car.
- **Gliding transitions between views**; on the 8/16-bit consoles this is an approximation.
- **Nintendo 64 (new, 1.1.7):** 8 MB `.z64` ROM using the PS1 game core with the software renderer; game music is stored in the ROM. Tested in mupen64plus (with a minimal test boot); the real libdragon boot and real hardware are not verified. No engine sound. 
- **Dreamcast (new, 1.1.7):** `.chd` (GD-ROM) disc built with KallistiOS 2.2.2 and the PS1 game core; music on the disc. Tested in flycast 2.7 with HLE boot (REIOS) using an unscrambled `1ST_READ.BIN`; with the real BIOS the disc only shows the BIOS menu (cause unknown) and real hardware is unverified. No engine sound. All compiled binaries live in [`dist/`](dist/) (with `SHA256SUMS.txt`). Tools to rebuild the Dreamcast (sh-elf toolchain script, flycast 2.7): [`tools/dreamcast/`](tools/dreamcast/). Pre-built compiler and KallistiOS (saves ~1 h of building): Release [`dreamcast-toolchain-v1`](https://github.com/andre-bismara/baja-challenge/releases/tag/dreamcast-toolchain-v1). The BIOS (`dc_boot.bin`, `dc_flash.bin`) is NOT in git; attach it when asking again.
- Limits: on 8/16-bit consoles the cockpit is built from text/sprites; on the SNES, because bank 0 is full, it only shows an "RPM" label and the wheel. Console builds compile but were not tested in an emulator.

## What is new in 1.1.2

Applies to Windows (EXE and MSI), macOS (DMG), Android (APK) and PlayStation (CHD).

- **More detailed cars.** On PC, smoothed normals and colours plus a paint gloss; on PS1 and
  Android, bumpers, grille, exhausts, wheel arches, door handles and spoked wheels.
- **Front wheels no longer flicker in corners.** On PC the steering is smoothed and the wheels no
  longer z-fight with the bodywork; on PS1 and Android the wheel draw order no longer flips.
- **New scenery:** cacti, maple trees and rocks built from the 3D models
  (`ferramentas/converter_props.py`), picked at random along the tracks. PS1 and Android use
  simplified versions of the same objects.
- The EXE installer clears the previous version's game files before installing over it.

## What is new in 1.1.0

- More trees and obstacles on all three tracks.
- Hitting a tree or rock (also side-on) now stops the car and spins it.
- Less sideways drift in bends, especially when braking or slowing down.
- Pause menu with **mono or stereo** output, effects volume and music volume.
- Cleaner car models on PS1 and Android.
- New **Neo Geo, Game Boy and Game Gear** versions.

## Console versions

Each version is adapted to its machine: low-polygon 3D on Android and PS1;
sprite-based pseudo-3D on Mega Drive, Super Nintendo and Neo Geo; simplified
pseudo-3D with chip sound on Game Boy and Game Gear.

- **Mega Drive:** music and engine are mono; in stereo mode only crash sounds are
  panned.
- **Game Boy:** racing runs at about 16 frames per second.
- **Super Nintendo:** the picture may update at 30 frames per second.
- **Neo Geo:** tested only in MAME with a minimal BIOS stand-in, not with an
  original BIOS or on real hardware. No BIOS is included. The original BIOS needs
  an SNK check routine in the cartridge, which is not distributed here: copy it
  from your own BIOS with
  `python3 consoles/neogeo/copiar_verificacao.py sp-s2.sp1 BajaChallenge-1.1.5-NeoGeo.neo`.
  For MAME, extract the ZIP and, with your `neogeo.zip` in `roms`, run
  `mame neogeo bajahd -rompath "roms;extracted_folder" -hashpath extracted_folder/hash`.
- **PlayStation:** this version builds and its logic was tested on a computer,
  but the disc was not tested in an emulator.

If you have the previous APK, **uninstall it first**: the signing key changed.

## Android version

The APK is an **adaptation**, not the original Python game: it uses the C race
logic and 3D renderer of the PlayStation version, compiled to WebAssembly and
drawn at 960×720 inside a small Android app. It has the 3 tracks, 4 cars,
3 opponents, 3 laps, jumps, the Lobo turbo, the recorded engine and the music
(simpler effects than on PC). It works offline and requests no permissions.

**Install:** download the APK on your phone, open it and allow installing apps
from that source when Android asks.

| On-screen button | Action |
|---|---|
| ◀ ▶ | Steer (menu: choose track) |
| ▲ ▼ | Menu: choose car |
| ACEL | Throttle (menu: start) |
| FREIO | Brake |
| MÃO | Handbrake |
| START | Start / pause (the Android Back button also pauses) |
| MENU | While paused: back to the menu |

While paused, ▲ ▼ select, ◀ ▶ change output and volumes, and ACEL confirms.

Keyboards and gamepads supported by the system WebView may also work. To build:
`bash android/build.sh` (dependencies are listed at the top of the script).

## Requirements (PC and Mac)

- **64-bit Python 3.10, 3.11, 3.12 or 3.13.** Very new Python versions may not
  have Panda3D yet. If installation fails, use 3.12.
- A graphics card with OpenGL 3.
- About 200 MB of free space for the libraries.

## Running on Windows

1. Install Python from <https://www.python.org/downloads/windows/> and tick
   **"Add python.exe to PATH"**.
2. Download the game (**Code → Download ZIP**) or clone it:
   ```powershell
   git clone https://github.com/andre-bismara/jogo-baja-challenge.git
   ```
3. Open PowerShell in the game folder.
4. First time only, create a virtual environment and install dependencies:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   If script execution is disabled, run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.
5. Play: `python main.py`

## Running on macOS

1. Install Python from <https://www.python.org/downloads/macos/> (Intel and
   Apple Silicon).
2. Download or clone the game and open Terminal in its folder.
3. First time only:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Play: `python main.py` (later, activate `.venv` first).

> On the first run the game generates its sound effects (a few seconds) and stores them
> in `sons_gerados/`. Delete that folder to generate them again.

## Controls (PC and Mac)

| Key | Action |
|-----|--------|
| **W** or **↑** | Accelerate |
| **S** or **↓** | Brake; when stopped, reverse |
| **A / D** or **← / →** | Steer |
| **Space** | Handbrake (slide through bends) |
| **C** | Change camera (rear, rear closer, inside the car, track only) |
| **R** | Put the car back on the track (after the race: restart) |
| **M** | Sound on/off |
| **N** | Music on/off |
| **Esc** or **P** | Pause: mono/stereo, volumes, back to the menu |
| **Enter** | Menu: start the race. Results: back to the menu |

In the menu, use the arrows (or click) to choose car and track. You can rev the
engine during the countdown.

**Tips:** off the track the car loses grip and speed. Before jumps, lifting off
the throttle helps you land straight. The gearbox is automatic.

## Project structure

```
main.py            # entry point: python main.py
requirements.txt   # dependencies (ursina and numpy)
jogo/
  dados.py         # car specs and track layouts
  obstaculos.py    # trees and rocks of each track
  pista.py         # layout, terrain, jumps, 3D mesh and scenery
  carro.py         # 3D models, physics (gearbox, jumps, skids) and AI driver
  sons.py          # synthesis of the sound effects
  modelos/         # converted car models
  audio_arquivos/  # engine recording and music
  audio.py         # real-time mixing (pitch and crossfade by RPM)
  shader.py        # simple lighting for Windows and macOS
  jogo.py          # menu, race, HUD, minimap and results
consoles/          # PS1, Mega Drive, SNES, Neo Geo, Game Boy and Game Gear
android/           # Android adaptation
ferramentas/       # converts the car models and prepares the audio
packaging/         # desktop installers
```

To create a car or track, edit `jogo/dados.py`: tracks are a list of (x, z)
points in metres plus terrain data, and cars are a set of numbers (speed,
acceleration, grip, engine revs, gears).

## Troubleshooting

- **`pip` cannot find `panda3d` or `ursina`:** your Python may be too new;
  install 3.12 and recreate the virtual environment.
- **`python` is not recognized on Windows:** reinstall with "Add python.exe to
  PATH", or use `py`.
- **No sound:** check the **M** key and the system audio output, or delete
  `sons_gerados/`.
- **Slow game:** close other programs; on laptops, plug in the charger and use
  the high-performance graphics mode.

## License and credits

The Apache 2.0 license (see `LICENSE`) covers the **code**. Models and audio
have their own terms. The models were simplified and converted for each platform
(the converted Datsun versions remain under CC BY-SA 4.0). Because two models are
**NC**, the game with these cars is for **non-commercial use** only.

| Model | Author | License |
|---|---|---|
| [Lancia Fulvia rallye](https://sketchfab.com/3d-models/lancia-fulvia-rallye-5f02ef9e0daf481aba8c8b51216c0a6b) (Gavião) | [Floppy](https://sketchfab.com/fastolfe) | CC BY-NC 4.0 |
| [(FREE) 1972 Datsun 240k GT](https://sketchfab.com/3d-models/free-1972-datsun-240k-gt-b2303a552b444e5b8637fdf5169b41cb) (Touro) | [Karol Miklas](https://sketchfab.com/karolmiklas) | CC BY-SA 4.0 |
| [Fiat 500 x Outlaw](https://sketchfab.com/3d-models/fiat-500-x-outlaw-f412bdec4b494692b9d5d9c03f4178ad) (Vespa) | [Subin](https://sketchfab.com/subink) | CC BY 4.0 |
| [Evo Rally Car](https://sketchfab.com/3d-models/evo-rally-car-9599f1489f71468ba1c057724b0a167b) (Lobo) | [Mateusz Woliński](https://sketchfab.com/jeandiz) | CC BY-NC 4.0 |

Music: made with Suno (medievalscherzo625), subject to the terms of the plan
used. Engine: "audi v8 acceleration sound" recording (freesound_community).
Sky textures ship with Ursina (MIT license).
