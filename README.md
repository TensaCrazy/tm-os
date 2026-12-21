# TM OS — sistema arcade da TM GAMES

Sistema operacional arcade da **TM GAMES** (@tm.games.ac), baseado no
[Batocera](https://batocera.org) enxuto, com o **TM ArcaHit** como cérebro:
um programa que abriga os emuladores **FBNeo** e **MAME**, escolhe o melhor
emulador para cada jogo e deixa a máquina pronta para o jogador — ligar,
ver a intro da TM GAMES e cair direto no cardápio de jogos, sem perceber
emulador nenhum por baixo.

> **Estado: pré-alfa.** A configuração dos 4 alvos foi validada no Kconfig
> do Buildroot, mas nenhuma imagem foi compilada ainda. A primeira
> compilação (x86_64) está em andamento com o kit deste repositório.

## O que o TM OS faz

- **Boot direto no cardápio:** intro animada TM GAMES → menu único
  **TM ARCADE** em modo quiosque (código de desbloqueio do operador:
  `abbaba`) → jogo em tela cheia → voltar retorna ao menu.
- **ArcaHit:** escaneia as ROMs, recomenda FBNeo ou MAME por jogo (com o
  motivo por escrito), troca o modo Neo Geo **MVS ↔ AES ↔ UniBIOS** por
  jogo, gera os remapeamentos de botões por jogo (painel de 6 botões,
  controles tipo Xbox/PlayStation), corrige a inversão P1/P2 das placas
  Zero Delay genéricas, calibra o painel e oferece uma página web local
  de configuração (Wi-Fi, volume, envio de jogos, energia).
- **4 imagens:** x86_64 (PC/NUC/mini PC), Raspberry Pi 4, Pi 5 e Pi 3
  (esta sem MAME standalone, por desempenho).

## Como compilar

Requisitos: Linux com Docker, 12 GB de RAM (32 GB ideal), ~150 GB livres
para o alvo PC (250 GB para os quatro). A primeira compilação leva horas.

```bash
bash compilar-tm-os.sh x86_64   # ou: bcm2711, bcm2712, bcm2837, todos
```

O script clona o Batocera no commit validado `fbbdd380`, aplica as boards
TM e o overlay, confere a configuração dos alvos e compila. A imagem sai
em `output/<alvo>-tmgames/images/*.img.gz`. Detalhes em
[docs/PARA-O-COMPILADOR.md](docs/PARA-O-COMPILADOR.md) e
[docs/GUIA-COMPILAR-NA-NUVEM.md](docs/GUIA-COMPILAR-NA-NUVEM.md).

## Estrutura

- `compilar-tm-os.sh` — script de compilação (clona, aplica, confere, compila)
- `batocera-*-tmgames.board` — boards dos 4 alvos
- `overlay-tmgames/` — overlay TM: ArcaHit, serviço de boot, intro, quiosque
- `gerar-intro-boot.py` — gera a animação de boot a partir da logo TM GAMES
  (os arquivos binários da intro — `splash.mp4` e `boot-logo.png` — são
  gerados por ele e não ficam neste repositório)
- `windows/launcher.go` — lançador do ArcaHit.exe para testar no Windows
  (roteiro em [docs/TESTE-WINDOWS.md](docs/TESTE-WINDOWS.md))
- `docs/` — plano do sistema, guias de compilação, encoders e calibração
  do painel de 6 botões

## Licenças e avisos

- O TM OS é uma modificação do Batocera (**LGPLv3**): as alterações TM
  vivem só nas boards `*-tmgames` e no overlay `overlay-tmgames/`, cujo
  código-fonte é este repositório.
- O ArcaHit não inclui código de terceiros. Ele conversa com FBNeo e MAME
  já instalados; nenhum emulador é distribuído aqui.
- **Atenção à licença do FBNeo:** ela proíbe uso com lucro monetário e
  exige publicar alterações. O MAME é GPL-2.0+. O uso comercial em
  máquinas pagas é decisão dos sócios da TM GAMES, ainda em aberto —
  ver [docs/PLANO-TM-OS.md](docs/PLANO-TM-OS.md).
- **Nenhuma ROM ou BIOS é incluída.** ROMs e BIOS são responsabilidade de
  quem usa, conforme os direitos de cada jogo.

Projeto da TM GAMES — TensaCrazy e Thalis.


## ArcaHit para Windows

Baixe o `tm-arcahit-windows.zip` na [release mais recente](https://github.com/TensaCrazy/tm-os/releases/tag/v0.2.0), extraia e abra o **ArcaHit.exe** (ícone "AH"): na primeira vez ele prepara RetroArch, FBNeo e MAME sozinho e abre a janela com a lista de jogos, capas e botão Jogar.
