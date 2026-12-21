# TM OS — plano do sistema operacional da TM GAMES

Pergunta de Mateus (20/12/2026): dá para transformar o ArcaHit num sistema
operacional baseado em Linux, igual ao Batocera, mas nosso?

Resposta curta: **dá — e a base já está meio caminho andada.** O Batocera
enxuto preparado em 16/12/2026 já é um sistema Linux próprio em potencial:
kernel, boot e drivers do Batocera, mas só com MAME + FBNeo. O que faltava
era o cérebro TM por cima — que é o ArcaHit. Este plano junta os dois.

## O que já está pronto e conferido (20/12/2026)

- **Board TM** (`batocera-x86_64-tmgames.board`): alvo x86_64 próprio que
  desliga todos os sistemas de console/portátil/computador, Kodi e Steam, e
  liga só EmulationStation, RetroArch, FBNeo e MAME (atual, 2003-Plus e
  standalone).
- **ArcaHit integrado na imagem** (overlay `board/batocera/tmgames/`):
  - `/usr/bin/arcahit` + programa em `/usr/share/arcahit/` com a base de
    31.191 jogos;
  - serviço de boot `S96arcahit`: ao ligar a máquina, escaneia
    `/userdata/roms` e sobe a página de configuração na rede local
    (porta 8765) — o operador configura emulador e BIOS MVS/AES pelo
    celular, sem abrir a máquina;
  - dados graváveis em `/userdata/system/arcahit` (a raiz do sistema é
    somente-leitura, como deve ser num fliperama);
  - `arcahit export-batocera`: gera `gamelist.xml` por sistema
    (mame/fbneo/neogeo) com emulador/core por jogo e os `.opt` de BIOS
    Neo Geo, prontos para instalar no EmulationStation.
- **Configuração validada de verdade**: o defconfig foi expandido pelo
  Kconfig do Buildroot e o `.config` final confirma — `ALL_SYSTEMS`
  desligado, Kodi desligado, Steam desligado, FBNeo/MAME/Python ligados,
  overlay TM presente. Não é mais só "símbolo conferido no olho".
- **O que falta para a imagem existir**: compilar. Requisitos da máquina
  de build: Linux com Docker, 12 GB de RAM (o MAME é o pacote pesado),
  ~150 GB de disco livre e horas de compilação na primeira vez. A máquina
  atual do Muse (7,8 GB, sem Docker) não dá conta do build completo com
  segurança; o caminho é compilar num PC Linux forte (pode ser o PC do
  Windows com dual boot ou uma VM Linux bem dimensionada) seguindo o
  `GUIA-BATOCERA-ENXUTO.md`, que já está escrito.

## Como a máquina liga (exigência de Mateus, 20/12/2026)

Quem joga nunca vê emulador, desktop nem terminal. A sequência de boot do
TM OS é:

1. **Intro animada TM** (vídeo de 8 s em 1080p, sem texto de boot): fundo
   azul-marinho com scanlines, a **logo oficial TM GAMES** (pixelada, com
   o invasor e o joystick — arquivo enviado por Mateus em 20/12/2026,
   extraída do fundo azul para PNG transparente em
   `~/workspace/tm-games/logo/`) se monta bloco a bloco com brilho azul,
   o texto clássico **"ARCADE MACHINE"** surge abaixo e o "INSERT COIN"
   âmbar pisca até o cardápio assumir, com "TM OS" discreto no rodapé. O
   vídeo roda enquanto o sistema carrega por baixo, então o tempo de boot
   vira parte do show. Dá para trocar por outra arte depois: basta colocar
   um vídeo novo na pasta `splash` da máquina, ou regenerar com o script
   `gerar-intro-boot.py` do pacote de fontes;
2. **Cardápio direto, lista única** — o EmulationStation abre em tela
   cheia já na lista **TM ARCADE** (todos os jogos juntos), com os
   sistemas mame/fbneo/neogeo **escondidos** e sem etiqueta de sistema
   nos nomes: o jogador não sabe nem precisa saber qual emulador roda
   cada jogo. O modo **quiosque** (`UIMode=Kiosk`) trava o menu de
   configurações e o menu do RetroArch (hotkey + B), e o MAME
   standalone roda sem telas de informação/aviso (`skip_gameinfo`);
3. **Jogo em tela cheia** — o emulador (FBNeo ou MAME, conforme o ArcaHit
   configurou) roda por baixo, invisível: o jogador vê só o jogo;
4. **Sair volta ao cardápio** — combinação de saída do controle encerra o
   jogo e retorna à lista, sem passar por nenhuma tela de emulador.

A configuração pelo operador é feita fora da tela do jogador: página do
ArcaHit na rede local (celular/PC), com o botão **Aplicar no cardápio**
(instala lista, emuladores e BIOS e reinicia o cardápio), ou destravando
o quiosque com o **código TM** (controle: direita, baixo, baixo, direita,
baixo, direita, a partir do menu principal; teclado: Esc, Enter, Enter,
Esc, Enter, Esc). Recuperação se esquecer: apagar a linha `UIMode` do
`es_settings.cfg`. No boot, o serviço do ArcaHit (S30) roda **antes** do
EmulationStation (S31): escaneia as ROMs e aplica o cardápio, então a
lista já nasce atualizada.

**Botões por jogo (painel de 6 botões e controles Xbox/PlayStation).**
As máquinas TM têm 6 botões, mas cada jogo usa os seus (Neo Geo/MVS:
A B C D). Na página do ArcaHit, cada jogo tem família de botões (Neo Geo,
luta 6 botões, Mortal Kombat, genéricos) e perfil (qual botão do jogo
vai em qual botão do controle), com editor botão a botão e perfis salvos
pelo operador. O **controle da máquina** é uma escolha global: painel
arcade de 6 botões (posições 1 2 3 / 4 5 6), controle Xbox ou controle
PlayStation — os perfis e o editor seguem o controle escolhido (no
painel, o padrão do Neo Geo é o **MVS TM**, A B C em cima e D embaixo, e
o do MK é o painel clássico HP Block HK / LP LK; no controle, o Neo Geo
usa A esquerda, B baixo, C cima, D direita e o MK põe o Block no ombro).
Ao aplicar, o ArcaHit gera o remapeamento de verdade: arquivo `.rmp` por
jogo para o RetroArch (FBNeo e MAME libretro) e `ctrlr` + ini por jogo
para o MAME standalone (com a ordem de botões de cada controle), e
configura o FBNeo para o dispositivo certo (painel de 6 botões ou
controle moderno). Se a fiação de uma máquina for diferente da convenção,
o editor de botões corrige jogo a jogo.

**Controles Xbox e PlayStation** funcionam com fio (USB) e sem fio
(Bluetooth): os drivers já vêm na imagem (xpad para Xbox, hid-playstation
para PS4/PS5, hid-sony para PS3, BlueZ para o pareamento — conferidos
nas quatro configurações). O operador pareia o controle sem fio e faz a
configuração dele uma vez no menu de controles (desbloqueando o quiosque
com o código TM); depois o controle é reconhecido sozinho, com ficha e
start nos botões de menu do controle. O jogador só pega o controle e
joga.

**Jogador 1 e 2 fixos (placas Zero Delay).** As máquinas TM usam placas
Zero Delay genéricas (DragonRise 0079:0006): duas placas gêmeas, sem
número de série, cuja ordem de enumeração troca o jogador 1 com o 2. O
TM OS corrige em três camadas: o quirk do kernel
(`usbhid.quirks=0x0079:0x0006:0x040`, correção documentada para esse
encoder) entra na linha de boot das quatro imagens; a página do ArcaHit
tem a seção **Jogadores 1 e 2**, onde o operador clica em detectar,
aperta um botão de cada lado e o ArcaHit aprende a porta física (ou o
número de série, quando a placa tem) de cada jogador, fixando os índices
no RetroArch, no MAME (JOYCODE) e no cardápio, com botão de inverter;
e a montagem mantém a placa do jogador 1 sempre na mesma porta USB
(etiqueta P1). Em 20/12/2026 os sócios decidiram **manter as Zero Delay
com a correção do TM OS**; as alternativas (GP2040-CE em Pico, I-PAC2,
Xin-Mo XM-10) ficam comparadas em `ENCODERS-TM.md` para revisão futura.
A fiação TM é sequencial (terminal 1 na posição 1, 2 na 2...), então o
TM OS já instala o mapeamento do painel dessa fiação (posições 1–6 nos
terminais 1–6, ficha no 9, start no 10 — o mapeamento de fábrica do
Batocera para a DragonRise trocaria os botões e nem mapeia L/R); a
calibração guiada do ArcaHit (apertar as posições na ordem, na página de
configuração) corrige qualquer desvio, como ficha/start em outros
terminais. A folha de bancada é `CALIBRACAO-PAINEL-6-BOTOES.md`.

O menu do operador vive na página do ArcaHit (seção Sistema: Wi-Fi com
busca e conexão por senha via `batocera-wifi`, volume e saída de áudio
via `batocera-audio`, reiniciar cardápio/máquina e desligar; remapeamento
nas seções de jogadores, calibração e botões por jogo) e, como segunda
porta, no menu completo do sistema após o código TM. O gerenciador de
arquivos abre com **F1** após o desbloqueio (o ES só aceita F1 na
interface completa; conferido em `SystemView.cpp`): é o PCManFM, já
presente nas quatro imagens e lançado pelo `filemanagerlauncher` do
Batocera em `/userdata`, com barra lateral e abas pré-configuradas. O
Nautilus não existe na árvore do Buildroot do Batocera (faltam libadwaita
e o restante do GNOME); Mateus decidiu em 20/12/2026 manter o PCManFM no
F1. No Pi 3 não há F1 (sem Xorg nessa imagem).

## Hardware suportado (exigência de Mateus, 20/12/2026)

O TM OS sai em **quatro imagens**, todas com o mesmo comportamento (splash
TM → cardápio quiosque → jogo invisível por baixo) e o mesmo ArcaHit:

| Imagem | Hardware | Vídeo | Observações |
|---|---|---|---|
| `x86_64-tmgames` | PC comum, NUC e mini PC | Intel integrado (i915/iris/crocus), AMD integrado e dedicado (radeonsi + Vulkan), Nvidia dedicado (driver aberto RTX 20xx+ e legados 580/470 para GTX antigas) | Drivers conferidos na configuração final da imagem. Atom 64-bit (Bay Trail em diante) roda nesta imagem; Atom 32-bit antigo e GMA 3600 (PowerVR) não têm suporte atual. PC só-32-bit não tem imagem (o Batocera atual é 64-bit). |
| `bcm2711-tmgames` | Raspberry Pi 4 | VideoCore VI (Mesa) | FBNeo excelente em 2D/CPS/Neo Geo; MAME atual para os jogos que pedem, MAME 2003-Plus de reserva. |
| `bcm2712-tmgames` | Raspberry Pi 5 | VideoCore VII (Mesa) | O Pi mais forte: melhor margem para MK com som DCS no MAME. |
| `bcm2837-tmgames` | Raspberry Pi 3 | VideoCore IV (Mesa) | Sem MAME standalone (desempenho): FBNeo é o principal, MAME 2003-Plus cobre os clássicos; MK2 pode engasgar — a bancada decide jogo a jogo. |

As quatro configurações foram expandidas e conferidas no Kconfig
(20/12/2026): todas sem Kodi, sem sistemas de console, com FBNeo, MAME,
Python e o overlay TM. Portáteis e mini consoles (estilo RG35XX) ficam
para uma fase futura: cada aparelho pede seu board próprio, como faz o
Knulli (fork do Batocera para portáteis).

## Compilar na nuvem

Não é preciso um PC Linux forte em casa: uma VM por hora resolve. A opção
recomendada é a **Hetzner Cloud CCX33** (8 vCPUs dedicados, 32 GB de RAM,
240 GB NVMe) a **€ 0,189/hora** (preço conferido em 20/12/2026) — a
primeira compilação, de 2 a 5 horas, custa menos de € 1. O pacote
`tm-os-fontes.tar.gz` + o script `compilar-tm-os.sh` fazem todo o
trabalho na VM: o Batocera é baixado na **versão travada** contra a qual
o board TM foi validado (commit `fbbdd380`), a configuração final é
conferida antes de compilar (só FBNeo + MAME + Python; qualquer desvio
para o build na hora) e o log fica em `build-tm-os.log`, com retomada
rodando o script de novo. O passo a passo está em
`GUIA-COMPILAR-NA-NUVEM.md`.
GitHub Actions gratuito não serve (disco insuficiente para a árvore de
build); Oracle Cloud gratuito é ARM e pode não rodar o contêiner x86_64
do build.

## Os três caminhos para o "nosso sistema"

### Caminho 1 — TM OS sobre o Batocera (recomendado, é o que está montado)

Fork enxuto do Batocera com board TM, identidade visual TM e o ArcaHit
como cérebro de configuração. Herda kernel, drivers de GPU/áudio/controle,
boot rápido, EmulationStation e o ecossistema de atualizações do projeto.
Esforço: compilar, testar numa máquina, ajustar. Manutenção: acompanhar as
versões do Batocera e reaplicar o board/overlay TM (arquivos separados,
sem tocar no código compartilhado — do jeito que o próprio projeto pede
para customizações de board).

### Caminho 2 — Buildroot próprio do zero

Montar a distribuição TM desde o kernel: Buildroot + Mesa + RetroArch +
MAME/FBNeo + EmulationStation (ou cardápio próprio) + ArcaHit. Controle
total (boot ainda mais rápido, imagem mínima, nada herdado), mas cada
driver novo, cada atualização de segurança e cada placa de PC diferente
vira problema nosso para sempre. É o caminho de meses de trabalho contínuo
— só vale se um dia a TM GAMES tiver uma pessoa dedicada ao sistema.

### Caminho 3 — Debian appliance

Debian mínimo instalado no SSD, boot direto no cardápio, ArcaHit e
emuladores como pacotes. Mais fácil de manter que o Buildroot próprio,
mais pesado e menos "console" que o Batocera (boot mais lento, mais
superfície para o jogador mexer). Bom plano B se o build do Batocera
travar em alguma placa específica.

## Roteiro em fases

**Fase 0 — agora:** teste do ArcaHit no Windows com as ROMs reais (matriz
FBNeo x MAME jogo a jogo). Sem isso, o TM OS nasce sem saber quais jogos
rodam onde.

**Fase 1 — primeira imagem TM OS:** compilar o board TM numa máquina de
build adequada, gravar num pendrive/SSD de teste, bootar numa máquina da
TM GAMES e conferir: sobe direto na lista TM ARCADE (sem sistemas de
emulador à vista), ArcaHit responde na rede local, os 5 jogos de teste
abrem no emulador certo sem telas de aviso, sair volta à lista,
coin/start dos dois jogadores, som, código TM destrava o quiosque e
desligamento pelo menu. Critério de aprovação igual ao do roteiro de
bancada de 16/12/2026.

**Fase 2 — produto:** identidade TM no boot e no cardápio, botão
"Aplicar no cardápio" na página do ArcaHit (já existe: instala lista,
gamelists e BIOS com
backup automático do anterior), imagem versionada (TM OS 1.0, 1.1...) com
arquivo de atualização, e uma máquina piloto em uso real por uma semana
antes de replicar nas demais.

**Fase 3 — só se fizer sentido:** avaliar o Buildroot próprio (caminho 2)
ou recursos novos (Pix quando retomar, telemetria de uso das máquinas,
atualização remota). Cada recurso novo entra como pacote/serviço TM
separado, sem remendar o sistema base.

## Licenças — o ponto que os sócios precisam decidir

- **Batocera**: LGPLv3. Usar e modificar é permitido; distribuir a imagem
  modificada pede manter os avisos e disponibilizar o fonte modificado.
  As diretrizes do projeto pedem que o Batocera permaneça gratuito e não
  seja usado para lucro — é uma diretriz do projeto, separada do texto da
  licença, e vale pesar na decisão de como a TM GAMES posiciona o TM OS
  (sistema interno das próprias máquinas x produto vendido).
- **FBNeo**: licença não-comercial (proíbe lucro monetário). É o elo mais
  frágil para máquina paga — o MAME (GPL) é o caminho comercialmente
  limpo. A matriz da Fase 0 ajuda aqui: quanto mais jogos vencerem no
  MAME, menos o TM OS depende do FBNeo.
- **ROMs e BIOS**: nenhum sistema operacional resolve direitos sobre
  jogos. ROM comercial em máquina paga é risco jurídico separado, para
  avaliação dos sócios com advogado.

Nada disso impede construir e testar o TM OS internamente; impede decidir
no escuro como ele vai para máquinas de clientes.

## Decisões pendentes dos sócios

1. Máquina de build: qual PC Linux (ou VM) compila a primeira imagem?
2. Posicionamento: TM OS só interno das máquinas TM, ou produto para
   vender/alugar para terceiros um dia? (muda o peso das licenças)
3. Emulador principal das máquinas pagas: FBNeo, MAME ou híbrido por jogo
   (a matriz da Fase 0 responde com dados)?

## Atualização 20/12/2026 (noite) — simplicidade total

Decisão do Mateus: o TM OS é o mais simples possível.

- **Sem página web e sem configuração pelo celular.** A configuração acontece na própria máquina: **START abre o menu do sistema** (rede, controles, áudio, sistema), como no Batocera.
- **Cardápio com capas:** ao ligar, intro TM GAMES → lista TM ARCADE com as capas dos jogos. As capas são baixadas automaticamente na inicialização (repositório público de thumbnails do libretro) quando há internet, e o raspador do EmulationStation (ScreenScraper) completa o que faltar pelo menu.
- **ArcaHit invisível:** continua escolhendo emulador, BIOS e botões por jogo nos bastidores, sem tela própria no TM OS.
- **Sem tarjas do RetroArch:** nome do jogo/núcleo não aparece ao abrir o jogo.
- **Windows:** o ArcaHit virou janela nativa (ícone "AH" pixelado branco): primeira abertura prepara os emuladores sozinha, lista com capas e botão Jogar.
