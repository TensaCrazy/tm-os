#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TM ArcaHit — programa que "abriga" MAME e FBNeo num lugar só.

Você coloca as ROMs numa pasta, o ArcaHit identifica cada jogo, recomenda
qual emulador roda melhor (FBNeo ou MAME), você confirma ou troca, e ele
lança o jogo no emulador certo — inclusive com a BIOS Neo Geo (MVS/AES/
UniBIOS) por jogo e a informação de qual tecla o Pix deve injetar como ficha.

Uso rápido:
    python3 arcahit.py scan /caminho/das/roms
    python3 arcahit.py list
    python3 arcahit.py set mk2.zip fbneo
    python3 arcahit.py bios mslug.zip AES_JAP
    python3 arcahit.py launch mslug.zip --dry-run
    python3 arcahit.py pix-info mk2.zip
    python3 arcahit.py export
    python3 arcahit.py web            # página de configuração no navegador

Só usa a biblioteca padrão do Python 3. Sem dependências.
"""

import argparse
import html
import json
import os
import shlex
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

BASE = Path(__file__).resolve().parent
GAMELIST_PATH = BASE / "dados" / "gamelist-fbneo.txt"


def _data_dir():
    """Onde ficam config/catálogo/export (gravável mesmo com o programa em área somente-leitura, ex.: imagem TM OS)."""
    env = os.environ.get("ARCAHIT_HOME") or os.environ.get("ABRIGO_HOME")  # nome antigo aceito
    if env:
        return Path(env)
    if os.access(BASE, os.W_OK):
        return BASE
    if Path("/userdata").is_dir():
        return Path("/userdata/system/arcahit")
    return Path.home() / ".local" / "share" / "arcahit"


DATA_DIR = _data_dir()
CONFIG_PATH = DATA_DIR / "config.json"
CATALOGO_PATH = DATA_DIR / "catalogo.json"
EXPORT_DIR = DATA_DIR / "export"

# Raiz gravável do Batocera/TM OS (testes podem apontar para outra pasta).
USERDATA = Path(os.environ.get("ARCAHIT_USERDATA") or os.environ.get("ABRIGO_USERDATA", "/userdata"))

# Cardápio TM: o jogador vê uma lista única de arcade; os sistemas
# (mame/fbneo/neogeo) ficam escondidos e o emulador roda por baixo.
COLECAO_TM = "TM ARCADE"
ES_SETTINGS_TM = {
    # (tipo, valor) — chaves conferidas no fonte do EmulationStation do Batocera.
    "UIMode": ("string", "Kiosk"),
    # Código TM de desbloqueio (posições SNES: a=direita, b=baixo).
    # Controle: direita, baixo, baixo, direita, baixo, direita.
    # Teclado: Esc, Enter, Enter, Esc, Enter, Esc.
    "UIMode_passkey": ("string", "abbaba"),
    "StartupSystem": ("string", COLECAO_TM),
    "StartupOnGameList": ("bool", "true"),
    "HiddenSystems": ("string", "mame;fbneo;neogeo"),
    "HiddenSystemsShowGames": ("bool", "true"),
    "CollectionSystemsCustom": ("string", COLECAO_TM),
    "CollectionSystemsAuto": ("string", ""),
    "UseCustomCollectionsSystemEx": ("string", "false"),  # nunca agrupar: coleção no topo
    "CollectionShowSystemInfo": ("bool", "false"),  # sem [MAME]/[FBNEO] no nome do jogo
    "CheckBiosesAtLaunch": ("bool", "false"),  # o ArcaHit já confere a BIOS no scan
    "QuickSystemSelect": ("bool", "false"),
    "ShowHelpPrompts": ("bool", "true"),
    "DrawFramerate": ("bool", "false"),
}

BIOS_NEOGEO = ["DIPSWITCH", "MVS_EUR", "MVS_USA", "MVS_JAP", "AES_EUR", "AES_JAP", "UNIBIOS"]
BIOS_LABEL = {
    "DIPSWITCH": "BIOS do DIP switch",
    "MVS_EUR": "Arcade MVS Europe/Asia (inglês)",
    "MVS_USA": "Arcade MVS USA (inglês, censurado)",
    "MVS_JAP": "Arcade MVS Japan (japonês)",
    "AES_EUR": "Console AES Europe/Asia (inglês)",
    "AES_JAP": "Console AES Japan (japonês)",
    "UNIBIOS": "Universe BIOS (cheats, troca AES/MVS)",
}

# Jogos em que o MAME costuma vencer hoje (som/timing mais maduros).
# É recomendação de partida: o teste de bancada na placa real decide.
MAME_RECOMENDADO = {
    "mk": "Midway T-Unit: som DCS e timing mais maduros no MAME; FBNeo roda mais leve. Confirmar na bancada.",
    "mk2": "Midway T-Unit: som DCS e timing mais maduros no MAME; FBNeo roda mais leve. Confirmar na bancada.",
    "mk3": "Midway Wolf-Unit: som DCS e timing mais maduros no MAME; FBNeo roda mais leve. Confirmar na bancada.",
    "umk3": "Midway Wolf-Unit: som DCS e timing mais maduros no MAME; FBNeo roda mais leve. Confirmar na bancada.",
}

FBNEO_RECOMENDADO = {
    "ssriders": "Konami GX064 completo no FBNeo (2P e 4P), leve e com baixo input lag.",
}

# Placas 3D / baseadas em console em que o MAME costuma ser mais maduro.
MAME_HARDWARE = ["system 11", "system 12", "system 22", "system 23",
                 "model 1", "model 2", "model 3", "zn-1", "zn-2",
                 "hyper neo geo 64", "sega st-v", "namco system 10"]

# Arquivos que são BIOS, não jogo.
BIOS_SETS = {"neogeo", "pgm", "skns", "decocass", "stvbios", "hng64", "naomi",
             "awbios", "isgsm", "coh1000a", "coh1002a", "coh1002m", "coh1002t",
             "coh1002v", "chihiro", "sys573", "konamigv", "atluspsx"}

# Hardware de console/computador no FBNeo: fora do escopo arcade da TM GAMES.
CONSOLE_KEYWORDS = ["snes", "super famicom", "nes", "famicom", "genesis", "mega drive",
                    "master system", "game boy", "game gear", "zx spectrum", "coleco",
                    "pc engine", "turbografx", "msx", "commodore", "amiga", "atari 2600",
                    "atari 7800", "sg-1000", "sega cd", "mega cd", "32x", "channel f"]

# --------------------------------------------------------------------------
# Botões por jogo (painel arcade de 6 botões)
#
# As máquinas TM têm 6 botões para contemplar todo mundo, mas cada jogo usa
# os seus (Neo Geo/MVS usa 4: A B C D). O ArcaHit guarda, por jogo, uma
# família de botões e um perfil (qual botão do jogo vai em qual posição do
# painel) e gera o remapeamento de verdade:
#   - RetroArch (FBNeo e MAME libretro): arquivo .rmp por jogo em
#     configs/retroarch/config/remaps/<core>/<rom>.rmp;
#   - MAME standalone: arquivo ctrlr + ini por jogo (configs/mame/).
#
# Posições do painel (convenção do painel de 6 botões do FBNeo/RetroArch):
#   1 2 3   (fileira de cima)
#   4 5 6   (fileira de baixo)
# Posição -> botão RetroPad: 1=Y, 2=X, 3=L, 4=B, 5=A, 6=R.
# Se a fiação da máquina for outra, ajuste no editor de botões da página.
# --------------------------------------------------------------------------

PAINEL_RETROPAD = {1: "y", 2: "x", 3: "l", 4: "b", 5: "a", 6: "r"}
RETROPAD_PAINEL = {v: k for k, v in PAINEL_RETROPAD.items()}

# Tipo de controle da máquina. O painel arcade é o padrão das máquinas TM;
# controles tipo Xbox/PlayStation (com fio ou Bluetooth) também são
# suportados: o RetroArch reconhece os dois por autoconfig (posição dos
# botões), e o ArcaHit gera os perfis no layout de cada controle.
CONTROLES = {
    "painel6": "Painel arcade de 6 botões",
    "gamepad-xbox": "Controle Xbox (360/One/Series e compatíveis)",
    "gamepad-ps": "Controle PlayStation (PS3/PS4/PS5)",
}
# Rótulos dos botões do controle para o editor (nome RetroPad -> rótulo).
ROTULOS_CONTROLE = {
    "painel6": {1: "painel 1 (cima-esq)", 2: "painel 2 (cima-meio)", 3: "painel 3 (cima-dir)",
                4: "painel 4 (baixo-esq)", 5: "painel 5 (baixo-meio)", 6: "painel 6 (baixo-dir)"},
    "gamepad-xbox": {"b": "A (baixo)", "a": "B (direita)", "y": "X (esquerda)", "x": "Y (cima)",
                     "l": "LB", "r": "RB", "l2": "LT", "r2": "RT"},
    "gamepad-ps": {"b": "× (baixo)", "a": "○ (direita)", "y": "□ (esquerda)", "x": "△ (cima)",
                   "l": "L1", "r": "R1", "l2": "L2", "r2": "R2"},
}
# MAME standalone (sdljoy): botão RetroPad -> JOYCODE por tipo de controle.
# Xbox: ordem SDL A B X Y LB RB; PlayStation: □ × ○ △ L1 R1 L2 R2.
JOYCODE_CONTROLE = {
    "gamepad-xbox": {"b": "BUTTON1", "a": "BUTTON2", "y": "BUTTON3", "x": "BUTTON4",
                     "l": "BUTTON5", "r": "BUTTON6", "l2": "ZAXIS_POS", "r2": "RZAXIS_POS"},
    "gamepad-ps": {"y": "BUTTON1", "b": "BUTTON2", "a": "BUTTON3", "x": "BUTTON4",
                   "l": "BUTTON5", "r": "BUTTON6", "l2": "BUTTON7", "r2": "BUTTON8"},
}
# IDs libretro dos botões RetroPad (libretro.h).
RETROPAD_ID = {"b": 0, "y": 1, "select": 2, "start": 3, "up": 4, "down": 5,
               "left": 6, "right": 7, "a": 8, "x": 9, "l": 10, "r": 11,
               "l2": 12, "r2": 13, "l3": 14, "r3": 15}
# Botões do painel sem uso no perfil vão para estes IDs (nunca SELECT/START,
# que são ficha e start; L2/R2 viram macros no Neo Geo, por isso vêm depois).
IDS_LIVRES = [14, 15, 12, 13]

# Famílias: botões do jogo e o ID libretro que cada emulador espera por botão.
# FBNeo com dispositivo "6-Button Panel" (conferido em retro_input.cpp);
# MAME: número do botão (BUTTON1..6) -> ID libretro do core MAME.
# IDs libretro por botão do jogo no FBNeo, por tipo de dispositivo:
# "painel6" = dispositivo 6-Button Panel; "gamepad" = dispositivo Modern
# (conferidos em retro_input.cpp do FBNeo). No MAME o número do botão não
# muda com o controle.
FAMILIAS_BOTOES = {
    "neogeo": {
        "rotulo": "Neo Geo (A B C D)",
        "botoes": ["A", "B", "C", "D"],
        "fbneo": {"painel6": {"A": 1, "B": 9, "C": 10, "D": 0},
                  "gamepad": {"A": 1, "B": 0, "C": 9, "D": 8}},
        "mame": {"A": 1, "B": 2, "C": 3, "D": 4},
    },
    "sf6": {
        "rotulo": "Luta 6 botões (socos/chutes)",
        "botoes": ["LP", "MP", "HP", "LK", "MK", "HK"],
        "fbneo": {"painel6": {"LP": 1, "MP": 9, "HP": 10, "LK": 0, "MK": 8, "HK": 11},
                  "gamepad": {"LP": 1, "MP": 9, "HP": 11, "LK": 0, "MK": 8, "HK": 13}},
        "mame": {"LP": 1, "MP": 2, "HP": 3, "LK": 4, "MK": 5, "HK": 6},
    },
    "mk": {
        "rotulo": "Mortal Kombat (HP LP Block LK HK Run)",
        "botoes": ["HP", "LP", "Block", "LK", "HK", "Run"],
        "fbneo": {"painel6": {"HP": 1, "LP": 9, "Block": 10, "LK": 0, "HK": 8, "Run": 11},
                  "gamepad": {"HP": 0, "LP": 8, "Block": 1, "LK": 9, "HK": 13, "Run": 11}},
        "mame": {"HP": 1, "LP": 2, "Block": 3, "LK": 4, "HK": 5, "Run": 6},
    },
    "generico6": {
        "rotulo": "Genérico 6 botões",
        "botoes": ["1", "2", "3", "4", "5", "6"],
        "fbneo": {"painel6": {"1": 1, "2": 9, "3": 10, "4": 0, "5": 8, "6": 11},
                  "gamepad": {"1": 0, "2": 8, "3": 1, "4": 9, "5": 13, "6": 11}},
        "mame": {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6},
    },
    "generico4": {
        "rotulo": "Genérico 4 botões",
        "botoes": ["1", "2", "3", "4"],
        "fbneo": {"painel6": {"1": 1, "2": 9, "3": 10, "4": 0},
                  "gamepad": {"1": 0, "2": 8, "3": 1, "4": 9}},
        "mame": {"1": 1, "2": 2, "3": 3, "4": 4},
    },
    "generico3": {
        "rotulo": "Genérico 3 botões",
        "botoes": ["1", "2", "3"],
        "fbneo": {"painel6": {"1": 1, "2": 9, "3": 10},
                  "gamepad": {"1": 0, "2": 8, "3": 1}},
        "mame": {"1": 1, "2": 2, "3": 3},
    },
    "generico2": {
        "rotulo": "Genérico 2 botões",
        "botoes": ["1", "2"],
        "fbneo": {"painel6": {"1": 1, "2": 9},
                  "gamepad": {"1": 0, "2": 8}},
        "mame": {"1": 1, "2": 2},
    },
}
# Número do botão do MAME -> ID libretro (core MAME/MAME 2003-Plus).
MAME_BOTAO_ID = {1: 0, 2: 8, 3: 1, 4: 9, 5: 10, 6: 11}
# Teclas padrão do MAME para o jogador 1 (ficam como alternativa no ctrlr).
MAME_TECLAS_P1 = {1: "KEYCODE_LCONTROL", 2: "KEYCODE_LALT", 3: "KEYCODE_SPACE",
                  4: "KEYCODE_LSHIFT", 5: "KEYCODE_Z", 6: "KEYCODE_X"}

# Perfis prontos por tipo de controle: botão do jogo -> botão RetroPad.
# No painel, os valores são as posições 1-6 (1 2 3 em cima, 4 5 6 embaixo)
# convertidas para RetroPad; no controle, são os botões do controle
# (b=baixo, a=direita, y=esquerda, x=cima, l/r=ombros, l2/r2=gatilhos).
PERFIS_BOTOES_PADRAO = {
    "neogeo": {
        "painel6": {
            "MVS TM — A B C em cima, D embaixo": {"A": 1, "B": 2, "C": 3, "D": 4},
            "Neo Geo 2×2 — A B em cima, C D embaixo": {"A": 1, "B": 2, "C": 4, "D": 5},
            "Neo Geo controle — A B embaixo, C D em cima": {"A": 4, "B": 5, "C": 1, "D": 2},
        },
        "gamepad": {
            "Neo Geo controle — A esquerda, B baixo, C cima, D direita": {"A": "y", "B": "b", "C": "x", "D": "a"},
            "Neo Geo clássico — A B embaixo, C D em cima": {"A": "b", "B": "a", "C": "y", "D": "x"},
        },
    },
    "sf6": {
        "painel6": {
            "Street Fighter — socos em cima, chutes embaixo": {"LP": 1, "MP": 2, "HP": 3, "LK": 4, "MK": 5, "HK": 6},
            "Invertido — chutes em cima, socos embaixo": {"LK": 1, "MK": 2, "HK": 3, "LP": 4, "MP": 5, "HP": 6},
        },
        "gamepad": {
            "Street Fighter controle — socos X Y LB, chutes A B RB": {"LP": "y", "MP": "x", "HP": "l", "LK": "b", "MK": "a", "HK": "r"},
            "Street Fighter controle — HP/HK nos gatilhos": {"LP": "y", "MP": "x", "HP": "r2", "LK": "b", "MK": "a", "HK": "l2"},
        },
    },
    "mk": {
        "painel6": {
            "MK clássico — HP Block HK / LP LK": {"HP": 1, "Block": 2, "HK": 3, "LP": 4, "LK": 5},
            "MK3/UMK3 — HP Block HK / LP Run LK": {"HP": 1, "Block": 2, "HK": 3, "LP": 4, "Run": 5, "LK": 6},
            "MK fileira — HP LP Block LK HK Run": {"HP": 1, "LP": 2, "Block": 3, "LK": 4, "HK": 5, "Run": 6},
        },
        "gamepad": {
            "MK controle — HP cima, LP esquerda, Block RB": {"HP": "x", "LP": "y", "Block": "r", "LK": "b", "HK": "a", "Run": "l"},
            "MK controle — Block no gatilho": {"HP": "x", "LP": "y", "Block": "r2", "LK": "b", "HK": "a", "Run": "l2"},
        },
    },
    "generico6": {
        "painel6": {
            "6 botões sequencial — 1 2 3 / 4 5 6": {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6},
        },
        "gamepad": {
            "6 botões controle — face + ombros": {"1": "b", "2": "a", "3": "y", "4": "x", "5": "l", "6": "r"},
        },
    },
    "generico4": {
        "painel6": {
            "4 botões — 1 2 3 em cima, 4 embaixo": {"1": 1, "2": 2, "3": 3, "4": 4},
            "4 botões 2×2 — 1 2 em cima, 3 4 embaixo": {"1": 1, "2": 2, "3": 4, "4": 5},
            "4 botões embaixo — 1 2 3 embaixo, 4 em cima": {"1": 4, "2": 5, "3": 6, "4": 3},
        },
        "gamepad": {
            "4 botões controle — baixo, direita, esquerda, cima": {"1": "b", "2": "a", "3": "y", "4": "x"},
        },
    },
    "generico3": {
        "painel6": {
            "3 botões em cima": {"1": 1, "2": 2, "3": 3},
            "3 botões embaixo": {"1": 4, "2": 5, "3": 6},
        },
        "gamepad": {
            "3 botões controle — baixo, direita, esquerda": {"1": "b", "2": "a", "3": "y"},
        },
    },
    "generico2": {
        "painel6": {
            "2 botões em cima": {"1": 1, "2": 2},
            "2 botões embaixo": {"1": 4, "2": 5},
        },
        "gamepad": {
            "2 botões controle — baixo e direita": {"1": "b", "2": "a"},
        },
    },
}

# Famílias por jogo conhecido (ponto de partida; dá para trocar na página).
FAMILIA_MK = {"mk", "mk2", "mk3", "umk3", "mk3p", "mk2p", "mkla1", "mkla2"}
FAMILIA_SF6 = {"sf2", "sf2ce", "sf2hf", "sf2t", "ssf2", "ssf2t", "sfa", "sfa2", "sfa3",
               "sfiii", "sfiii2", "sfiii3", "vsav", "vsav2", "vhunt2", "dstlk", "nwarr",
               "xmcota", "xmvsf", "msh", "mshvsf", "mvsc", "hs2", "spf2t", "ringdest",
               "jojo", "jojoba", "redearth", "sgemf", "cps2shock"}


# --------------------------------------------------------------------------
# Configuração e catálogo
# --------------------------------------------------------------------------

def config_padrao():
    if os.name == "nt":  # Windows
        caminhos = {
            "roms_dir": "",
            "retroarch": "retroarch.exe",
            "fbneo_core": "cores/fbneo_libretro.dll",
            "mame": "mame.exe",
            "mame_libretro_core": "cores/mame_libretro.dll",
            "mame_modo": "standalone",
            "retroarch_config_dir": "",
        }
    else:  # Linux / Batocera
        caminhos = {
            "roms_dir": "",
            "retroarch": "retroarch",
            "fbneo_core": "/usr/lib/libretro/fbneo_libretro.so",
            "mame": "mame",
            "mame_libretro_core": "/usr/lib/libretro/mame_libretro.so",
            "mame_modo": "standalone",
            "retroarch_config_dir": "",
        }
    return {
        "globais": {"neogeo_bios": "MVS_EUR", "emulador_padrao": "auto", "controle": "painel6"},
        "jogos": {},
        "perfis_botoes": {},
        "jogadores": {},  # perfis de botões salvos pelo operador: {familia: {nome: mapa}}
        "caminhos": caminhos,
    }


def resolver_binario(valor, relativos=(), comuns=()):
    """Acha o executável/core: valor do config, pastas ao lado do ArcaHit, locais comuns, PATH."""
    candidatos = []
    if valor:
        candidatos.append(Path(valor))
    for rel in relativos:
        candidatos.append(BASE / rel)
    for comum in comuns:
        candidatos.append(Path(comum))
    for c in candidatos:
        if c.exists():
            return str(c)
    if valor and shutil.which(valor):
        return valor
    return valor


def caminhos_resolvidos(cfg):
    cam = dict(cfg["caminhos"])
    if os.name == "nt":
        cam["retroarch"] = resolver_binario(
            cam["retroarch"],
            relativos=["retroarch/retroarch.exe", "RetroArch/retroarch.exe"],
            comuns=[r"C:\RetroArch-Win64\retroarch.exe", r"C:\RetroArch\retroarch.exe"])
        cam["mame"] = resolver_binario(
            cam["mame"],
            relativos=["mame/mame.exe", "MAME/mame.exe"],
            comuns=[r"C:\mame\mame.exe", r"C:\MAME\mame.exe"])
        ra_dir = Path(cam["retroarch"]).parent if cam["retroarch"] else BASE
        cam["fbneo_core"] = resolver_binario(
            cam["fbneo_core"],
            relativos=["retroarch/cores/fbneo_libretro.dll", "cores/fbneo_libretro.dll"],
            comuns=[str(ra_dir / "cores" / "fbneo_libretro.dll"),
                    r"C:\RetroArch-Win64\cores\fbneo_libretro.dll"])
        cam["mame_libretro_core"] = resolver_binario(
            cam["mame_libretro_core"],
            relativos=["retroarch/cores/mame_libretro.dll", "cores/mame_libretro.dll"],
            comuns=[str(ra_dir / "cores" / "mame_libretro.dll"),
                    r"C:\RetroArch-Win64\cores\mame_libretro.dll"])
    return cam


# --------------------------------------------------------------------------
# Preparar emuladores (Windows): baixar RetroArch + core FBNeo + MAME
# das fontes oficiais, para o usuário só abrir a pasta e clicar em executar.
# --------------------------------------------------------------------------

URL_7ZR = "https://www.7-zip.org/a/7zr.exe"
URL_RETROARCH = "https://buildbot.libretro.com/stable/1.22.2/windows/x86_64/RetroArch.7z"
URL_FBNEO_CORE = "https://buildbot.libretro.com/nightly/windows/x86_64/latest/fbneo_libretro.dll.zip"
URL_MAME = "https://github.com/mamedev/mame/releases/download/mame0289/mame0289b_x64.exe"

PREPARO = {"rodando": False, "log": [], "erro": None, "pronto": False}


def _existe(caminho):
    return bool(caminho) and Path(caminho).exists()


def status_emuladores(cfg=None):
    """O que já está instalado: retroarch, core FBNeo, MAME e ROMs."""
    cfg = cfg or carregar_config()
    cam = caminhos_resolvidos(cfg)
    roms_dir = pasta_roms()
    n_roms = 0
    if roms_dir.exists():
        n_roms = sum(1 for p in roms_dir.iterdir()
                     if p.is_file() and p.suffix.lower() in (".zip", ".7z"))
    return {
        "retroarch": cam["retroarch"] if _existe(cam["retroarch"]) else None,
        "fbneo": cam["fbneo_core"] if _existe(cam["fbneo_core"]) else None,
        "mame": cam["mame"] if _existe(cam["mame"]) else None,
        "roms": n_roms,
        "pasta_roms": str(roms_dir),
    }


def _baixar(url, destino, log):
    import urllib.request
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    log(f"Baixando {url} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "TM-ArcaHit/0.1"})
    baixado = 0
    marco = 10 * 1024 * 1024
    with urllib.request.urlopen(req) as resp, open(destino, "wb") as arq:
        while True:
            bloco = resp.read(1024 * 256)
            if not bloco:
                break
            arq.write(bloco)
            baixado += len(bloco)
            if baixado >= marco:
                log(f"  {baixado // (1024 * 1024)} MB baixados...")
                marco += 50 * 1024 * 1024
    log(f"  pronto: {destino.name} ({baixado // (1024 * 1024)} MB)")
    return destino


def _extrair_7z(sevenzr, arquivo, destino, log):
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    log(f"Extraindo {Path(arquivo).name} ...")
    r = subprocess.run([str(sevenzr), "x", "-y", f"-o{destino}", str(arquivo)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"falha ao extrair {Path(arquivo).name}: {r.stdout[-400:]} {r.stderr[-400:]}")


def _subir_conteudo(pasta, nome_exe, log):
    """Se o .exe ficou numa subpasta, sobe o conteúdo para a pasta alvo."""
    pasta = Path(pasta)
    achados = list(pasta.rglob(nome_exe))
    if not achados:
        return None
    exe = achados[0]
    if exe.parent != pasta:
        for item in exe.parent.iterdir():
            shutil.move(str(item), str(pasta / item.name))
        exe = pasta / nome_exe
    return exe


def _retroarch_sem_tarja(ra_dir, log):
    """Desliga as tarjas/notificações do RetroArch (nome do jogo, núcleo etc.)."""
    ajustes = {
        "video_font_enable": "false",
        "notification_show_when_menu_is_alive": "false",
        "notification_show_autoconfig": "false",
        "notification_show_cheats_applied": "false",
        "notification_show_config_override_load": "false",
        "notification_show_disk_control": "false",
        "notification_show_fast_forward": "false",
        "notification_show_netplay_extra": "false",
        "notification_show_patch_applied": "false",
        "notification_show_refresh_rate": "false",
        "notification_show_remap_load": "false",
        "notification_show_screenshot": "false",
        "notification_show_set_initial_disk": "false",
        "notification_show_sram_load": "false",
    }
    cfg_path = ra_dir / "retroarch.cfg"
    linhas = cfg_path.read_text(encoding="utf-8", errors="replace").splitlines() if cfg_path.exists() else []
    saida, vistos = [], set()
    for linha in linhas:
        chave = linha.split("=", 1)[0].strip() if "=" in linha else ""
        if chave in ajustes:
            saida.append(f'{chave} = "{ajustes[chave]}"')
            vistos.add(chave)
        else:
            saida.append(linha)
    for chave, valor in ajustes.items():
        if chave not in vistos:
            saida.append(f'{chave} = "{valor}"')
    cfg_path.write_text("\n".join(saida) + "\n", encoding="utf-8")
    log("Tarjas do RetroArch desligadas (sem nome do jogo/núcleo na tela).")


def preparar_emuladores(log=print):
    """Instala RetroArch + FBNeo + MAME ao lado do ArcaHit (só Windows)."""
    if os.name != "nt":
        log("A instalação automática é para o Windows. No TM OS os emuladores já vêm na imagem.")
        return False
    cfg = carregar_config()
    st = status_emuladores(cfg)
    tmp = BASE / ".tmp-preparar"
    tmp.mkdir(parents=True, exist_ok=True)
    sevenzr = tmp / "7zr.exe"
    if not sevenzr.exists():
        _baixar(URL_7ZR, sevenzr, log)
    if not st["retroarch"]:
        arq = _baixar(URL_RETROARCH, tmp / "RetroArch.7z", log)
        _extrair_7z(sevenzr, arq, BASE / "retroarch", log)
        if not _subir_conteudo(BASE / "retroarch", "retroarch.exe", log):
            raise RuntimeError("retroarch.exe não apareceu após a extração")
        log("RetroArch instalado.")
    st = status_emuladores(cfg)
    if not st["fbneo"]:
        import zipfile
        arq = _baixar(URL_FBNEO_CORE, tmp / "fbneo_libretro.dll.zip", log)
        ra_dir = Path(status_emuladores(cfg)["retroarch"]).parent
        (ra_dir / "cores").mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(arq) as z:
            z.extractall(ra_dir / "cores")
        log("Core FBNeo instalado.")
    st = status_emuladores(cfg)
    if not st["mame"]:
        arq = _baixar(URL_MAME, tmp / "mame0289b_x64.exe", log)
        destino = BASE / "mame"
        destino.mkdir(parents=True, exist_ok=True)
        log("Extraindo o MAME ...")
        r = subprocess.run([str(arq), f"-o{destino}", "-y"], capture_output=True, text=True)
        if r.returncode != 0 or not list(destino.rglob("mame.exe")):
            _extrair_7z(sevenzr, arq, destino, log)
        if not _subir_conteudo(destino, "mame.exe", log):
            raise RuntimeError("mame.exe não apareceu após a extração")
        log("MAME instalado.")
    roms = pasta_roms()
    roms.mkdir(parents=True, exist_ok=True)
    leia = roms / "LEIA-ME.txt"
    if not leia.exists():
        leia.write_text(
            "Coloque aqui os arquivos .zip das ROMs de arcade (ex.: mslug.zip, kof98.zip,\n"
            "mk2.zip, ssriders.zip) e o neogeo.zip (BIOS do Neo Geo). Depois volte ao\n"
            "ArcaHit e clique em Escanear.\n", encoding="utf-8")
    st = status_emuladores(cfg)
    if st["retroarch"]:
        _retroarch_sem_tarja(Path(st["retroarch"]).parent, log)
    log(f"Pronto: RetroArch {'OK' if st['retroarch'] else 'FALTA'} | "
        f"FBNeo {'OK' if st['fbneo'] else 'FALTA'} | MAME {'OK' if st['mame'] else 'FALTA'} | "
        f"ROMs na pasta: {st['roms']}")
    return bool(st["retroarch"] and st["fbneo"] and st["mame"])


def _preparar_em_thread():
    PREPARO["rodando"] = True
    PREPARO["erro"] = None
    PREPARO["log"] = []
    try:
        PREPARO["pronto"] = preparar_emuladores(log=PREPARO["log"].append)
    except Exception as e:  # noqa: BLE001 - erro vai para a página
        PREPARO["erro"] = str(e)
        PREPARO["log"].append(f"ERRO: {e}")
    finally:
        PREPARO["rodando"] = False


def carregar_config():
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            base = config_padrao()
            for secao in base:
                base[secao].update(cfg.get(secao, {}))
            return base
        except (json.JSONDecodeError, OSError):
            pass
    return config_padrao()


def salvar_config(cfg):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def carregar_catalogo():
    if CATALOGO_PATH.exists():
        try:
            return json.loads(CATALOGO_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def salvar_catalogo(cat):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CATALOGO_PATH.write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------
# Base de jogos do FBNeo (gamelist.txt oficial do projeto)
# --------------------------------------------------------------------------

def carregar_gamelist():
    indice = {}
    arquivos = []
    if GAMELIST_PATH.exists():
        arquivos = [GAMELIST_PATH]
    else:
        # Repositório público: o catálogo vai dividido em partes
        # (gamelist-fbneo-parte1.txt, parte2, ...) por limite de upload.
        arquivos = sorted(GAMELIST_PATH.parent.glob("gamelist-fbneo-parte*.txt"))
    linhas = []
    for arquivo in arquivos:
        linhas.extend(arquivo.read_text(encoding="utf-8", errors="ignore").splitlines())
    for linha in linhas:
        if not linha.startswith("|"):
            continue
        partes = [p.strip() for p in linha.split("|")]
        # ['', name, status, full name, parent, year, company, hardware, remarks, '']
        if len(partes) < 9 or partes[1] == "name" or not partes[1]:
            continue
        indice[partes[1].lower()] = {
            "shortname": partes[1].lower(),
            "status": partes[2],
            "titulo": partes[3],
            "parent": partes[4].lower(),
            "ano": partes[5],
            "empresa": partes[6],
            "hardware": partes[7],
            "obs": partes[8],
        }
    return indice


def eh_neogeo(entry):
    return bool(entry) and "neo geo" in entry["hardware"].lower()


def eh_console(entry):
    if not entry:
        return False
    hw = entry["hardware"].lower()
    if "neo geo" in hw:
        return False
    return any(k in hw for k in CONSOLE_KEYWORDS)


def recomendar(shortname, entry):
    """Devolve (emulador, motivo). emulador: 'fbneo', 'mame' ou 'ignorar'."""
    if shortname in BIOS_SETS:
        return "ignorar", "Arquivo de BIOS, não é jogo. Fica na pasta para os jogos usarem."
    if entry is None:
        return "mame", "Não está na lista do FBNeo v1.0.0.03. O MAME tem cobertura maior; conferir o romset."
    if eh_console(entry):
        return "ignorar", f"Hardware de console/computador ({entry['hardware']}), fora do escopo arcade da TM GAMES."
    status = entry["status"].upper()
    if "NW" in status:
        return "mame", "O FBNeo marca este jogo como NW (not working). Tentar o MAME."
    if status.startswith("X") or status == "X":
        return "mame", "Fora do build padrão do FBNeo (status X). Tentar o MAME."
    raiz = entry["parent"] or shortname
    if shortname in MAME_RECOMENDADO:
        return "mame", MAME_RECOMENDADO[shortname]
    if raiz in MAME_RECOMENDADO:
        return "mame", MAME_RECOMENDADO[raiz]
    if shortname in FBNEO_RECOMENDADO or raiz in FBNEO_RECOMENDADO:
        return "fbneo", FBNEO_RECOMENDADO.get(shortname) or FBNEO_RECOMENDADO[raiz]
    if eh_neogeo(entry):
        return "fbneo", "Neo Geo: FBNeo roda leve, com baixo input lag e troca MVS/AES/UniBIOS por opção."
    hw = entry["hardware"].lower()
    if any(k in hw for k in MAME_HARDWARE):
        return "mame", f"Placa 3D/baseada em console ({entry['hardware']}): o MAME costuma ser mais maduro e preciso aqui; o FBNeo foca no 2D. Confirmar na bancada."
    return "fbneo", f"Arcade 2D ({entry['hardware']}): driver presente no FBNeo, leve e com baixo input lag. MAME fica de reserva."


# --------------------------------------------------------------------------
# Botões por jogo: família, perfil e geração dos remapeamentos
# --------------------------------------------------------------------------

def familia_padrao(shortname, entry):
    if eh_neogeo(entry):
        return "neogeo"
    raiz = (entry or {}).get("parent") or shortname
    if shortname in FAMILIA_MK or raiz in FAMILIA_MK:
        return "mk"
    if shortname in FAMILIA_SF6 or raiz in FAMILIA_SF6:
        return "sf6"
    return "generico4"


def controle_da_maquina(cfg):
    controle = (cfg.get("globais", {}) or {}).get("controle") or "painel6"
    return controle if controle in CONTROLES else "painel6"


def dispositivo(controle):
    """Dispositivo libretro do FBNeo para o controle: painel6 ou gamepad (Modern)."""
    return "painel6" if controle == "painel6" else "gamepad"


def _mapa_retropad(mapa, botoes):
    """Normaliza um mapa para {botão do jogo: botão RetroPad}.

    Aceita posições do painel (1-6, formato antigo/pronto) e nomes RetroPad.
    """
    normalizado = {}
    for botao, alvo in (mapa or {}).items():
        if botao not in botoes:
            continue
        if isinstance(alvo, int) or (isinstance(alvo, str) and alvo.isdigit()):
            pos = int(alvo)
            if pos in PAINEL_RETROPAD:
                normalizado[botao] = PAINEL_RETROPAD[pos]
        elif alvo in RETROPAD_ID:
            normalizado[botao] = alvo
    return normalizado


def perfis_disponiveis(cfg, familia, controle=None):
    """Perfis prontos + salvos, para a família e o controle: {nome: mapa RetroPad}."""
    controle = controle or controle_da_maquina(cfg)
    disp = dispositivo(controle)
    botoes = FAMILIAS_BOTOES[familia]["botoes"]
    perfis = {}
    for nome, mapa in (PERFIS_BOTOES_PADRAO.get(familia, {}).get(disp, {}) or {}).items():
        perfis[nome] = _mapa_retropad(mapa, botoes)
    for nome, dados in (cfg.get("perfis_botoes", {}).get(familia, {}) or {}).items():
        if isinstance(dados, dict) and "mapa" in dados:
            if dados.get("dispositivo", disp) != disp:
                continue
            perfis[nome] = _mapa_retropad(dados["mapa"], botoes)
        else:  # formato antigo: mapa direto em posições do painel
            if disp == "painel6":
                perfis[nome] = _mapa_retropad(dados, botoes)
    return perfis


def resolver_botoes(jogo, cfg):
    """(familia, perfil, mapa botão->RetroPad, controle) efetivos do jogo."""
    controle = controle_da_maquina(cfg)
    override = cfg.get("jogos", {}).get(jogo["shortname"], {}).get("botoes", {}) or {}
    familia = (override.get("familia") or jogo.get("familia_botoes")
               or ("neogeo" if jogo.get("bios_neogeo") else familia_padrao(jogo["shortname"], None)))
    if familia not in FAMILIAS_BOTOES:
        familia = "generico4"
    botoes = FAMILIAS_BOTOES[familia]["botoes"]
    if override.get("mapa"):
        return familia, "personalizado", _mapa_retropad(override["mapa"], botoes), controle
    perfis = perfis_disponiveis(cfg, familia, controle)
    nome = override.get("perfil") or jogo.get("perfil_botoes")
    if nome not in perfis:
        nome = next(iter(perfis), None)
    return familia, nome, perfis.get(nome, {}), controle


def rotulo_botao_controle(retropad, controle):
    rotulos = ROTULOS_CONTROLE[controle]
    if controle == "painel6":
        return rotulos.get(RETROPAD_PAINEL.get(retropad, 0), retropad)
    return rotulos.get(retropad, retropad)


def resumo_mapa(mapa, controle):
    return ", ".join(f"{b}={rotulo_botao_controle(r, controle)}" for b, r in mapa.items())


def _rmp_linhas(mapa, ids_por_botao):
    """Linhas do .rmp do RetroArch para os 4 jogadores (RetroPad -> ID do core)."""
    linhas = []
    for jogador in (1, 2, 3, 4):
        atribuidos = {}
        for botao, retropad in mapa.items():
            if botao in ids_por_botao and retropad in RETROPAD_ID:
                atribuidos[retropad] = ids_por_botao[botao]
        livres = iter(IDS_LIVRES)
        for retropad in ("b", "y", "a", "x", "l", "r", "l2", "r2"):
            if retropad not in atribuidos:
                atribuidos[retropad] = next(livres, RETROPAD_ID[retropad])
        for retropad in ("b", "y", "select", "start", "up", "down", "left", "right",
                         "a", "x", "l", "r", "l2", "r2", "l3", "r3"):
            valor = atribuidos.get(retropad, RETROPAD_ID[retropad])
            linhas.append(f'input_player{jogador}_btn_{retropad} = "{valor}"')
        linhas.append(f'input_player{jogador}_analog_dpad_mode = "0"')
        linhas.append(f'input_player{jogador}_left_analog_x = "0"')
        linhas.append(f'input_player{jogador}_left_analog_y = "1"')
        linhas.append(f'input_player{jogador}_right_analog_x = "2"')
        linhas.append(f'input_player{jogador}_right_analog_y = "3"')
    return "\n".join(linhas) + "\n"


def gerar_rmp(jogo, cfg, core):
    """Texto do .rmp do jogo para o core ('fbneo' ou 'mame' libretro)."""
    familia, nome, mapa, controle = resolver_botoes(jogo, cfg)
    fam = FAMILIAS_BOTOES[familia]
    if core == "fbneo":
        ids = fam["fbneo"][dispositivo(controle)]
    else:
        ids = {b: MAME_BOTAO_ID[n] for b, n in fam["mame"].items()}
    cabecalho = (f"# TM ArcaHit — botões de {jogo['arquivo']} "
                 f"(família {familia}, perfil: {nome}, controle: {CONTROLES[controle]})\n"
                 f"# Mapa: {resumo_mapa(mapa, controle)}\n")
    return cabecalho + _rmp_linhas(mapa, ids)


def gerar_ctrlr_mame(jogo, cfg):
    """Arquivo ctrlr do MAME standalone com os botões do jogo (P1 e P2)."""
    familia, nome, mapa, controle = resolver_botoes(jogo, cfg)
    fam = FAMILIAS_BOTOES[familia]
    linhas = [f'<!-- TM ArcaHit — botões de {jogo["arquivo"]} '
              f'(família {familia}, perfil: {nome}, controle: {CONTROLES[controle]}) -->',
              '<mameconfig version="10">',
              f'    <system name="{jogo["shortname"]}">',
              '        <input>']
    indices = indices_jogadores(cfg)
    for jogador in (1, 2):
        joycode = indices[jogador][1]
        for botao, retropad in mapa.items():
            numero = fam["mame"].get(botao)
            if not numero:
                continue
            if controle == "painel6":
                joy = f"BUTTON{RETROPAD_PAINEL[retropad]}"
            else:
                joy = JOYCODE_CONTROLE[controle].get(retropad)
                if not joy:
                    continue
            seq = f"JOYCODE_{joycode}_{joy}"
            if jogador == 1 and numero in MAME_TECLAS_P1:
                seq += f" OR {MAME_TECLAS_P1[numero]}"
            linhas.append(f'            <port type="P{jogador}_BUTTON{numero}">'
                          f'<newseq type="standard">{seq}</newseq></port>')
    linhas += ['        </input>', '    </system>', '</mameconfig>', '']
    return "\n".join(linhas)


def gerar_ini_mame(jogo):
    """ini por jogo do MAME standalone apontando para o ctrlr do ArcaHit."""
    return (f"# TM ArcaHit — botões de {jogo['arquivo']}\n"
            f"ctrlr tm-{jogo['shortname']}\n")


# --------------------------------------------------------------------------
# Jogadores 1 e 2: placas encoder idênticas (Zero Delay/DragonRise e afins)
# --------------------------------------------------------------------------
# Duas placas Zero Delay são o mesmo dispositivo USB (0079:0006, sem número
# de série): a ordem em que o sistema as enumera pode trocar o jogador 1
# com o 2. A correção tem três camadas: o quirk do kernel na imagem TM OS
# (usbhid.quirks, no boot), a detecção aqui (o operador aperta um botão do
# jogador 1 e o ArcaHit aprende qual porta física é dele) e os índices
# fixos gerados no Aplicar (RetroArch, MAME e cardápio).

SYSFS = Path(os.environ.get("ARCAHIT_SYSFS") or os.environ.get("ABRIGO_SYSFS", "/sys"))
DEV_INPUT = Path(os.environ.get("ARCAHIT_DEV_INPUT") or os.environ.get("ABRIGO_DEV_INPUT", "/dev/input"))


def _ler_texto(caminho):
    try:
        return Path(caminho).read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def listar_controles():
    """Controles/encoders ligados, na ordem em que o RetroArch os enumera."""
    controles = []
    base = SYSFS / "class" / "input"
    if not base.is_dir():
        return controles
    for evento in sorted(base.glob("event*")):
        device = evento / "device"
        if not device.exists():
            continue
        input_dir = Path(os.path.realpath(device))
        porta = str(input_dir.parent.parent) if input_dir.parent.name == "input" else str(input_dir)
        js = None
        for filho in input_dir.iterdir() if input_dir.is_dir() else []:
            if filho.name.startswith("js") and filho.name[2:].isdigit():
                js = int(filho.name[2:])
        if js is None:
            continue  # sem joydev: teclado/mouse, não é controle de jogo
        vid = pid = serial = ""
        ancestral = input_dir
        for _ in range(6):
            if (ancestral / "id" / "vendor").exists():
                vid = _ler_texto(ancestral / "id" / "vendor")
                pid = _ler_texto(ancestral / "id" / "product")
                serial = _ler_texto(ancestral / "serial")
                break
            if ancestral.parent == ancestral:
                break
            ancestral = ancestral.parent
        controles.append({
            "nome": _ler_texto(device / "name") or evento.name,
            "evento": evento.name,
            "porta": porta,
            "vid": vid, "pid": pid, "serial": serial,
            "js": js,
            "syspath": str(Path(os.path.realpath(evento))),
            "chave": serial or porta,
        })
    controles.sort(key=lambda c: c["syspath"])
    for i, c in enumerate(controles):
        c["ra_index"] = i
    return controles


def jogadores_atribuidos(cfg):
    """{jogador: controle} aprendidos na detecção ({} se nunca detectou)."""
    aprendidos = cfg.get("jogadores", {}) or {}
    controles = listar_controles()
    atribuidos = {}
    usadas = set()
    for jogador in (1, 2):
        chave = aprendidos.get(str(jogador))
        if not chave or chave in usadas:
            continue
        for c in controles:
            if c["chave"] == chave:
                atribuidos[jogador] = c
                usadas.add(chave)
    return atribuidos


def indices_jogadores(cfg):
    """{jogador: (índice RetroArch, índice JOYCODE do MAME)} para P1 e P2."""
    atribuidos = jogadores_atribuidos(cfg)
    controles = listar_controles()
    indices = {}
    usados = set()
    for jogador in (1, 2):
        c = atribuidos.get(jogador)
        if c is None and len(controles) >= jogador:
            c = controles[jogador - 1]
        if c is not None:
            indices[jogador] = (c["ra_index"], c["js"] + 1)
            usados.add(c["ra_index"])
        else:
            indices[jogador] = (jogador - 1, jogador)
    return indices


def detectar_aperto(segundos=30, excluir=()):
    """Espera um botão ser apertado e devolve o controle que apertou.

    excluir: chaves de controles a ignorar (o já atribuído ao outro jogador).
    """
    import select
    import struct
    controles = [c for c in listar_controles() if c["chave"] not in excluir]
    abertos = {}
    for c in controles:
        caminho = DEV_INPUT / c["evento"]
        try:
            fd = os.open(caminho, os.O_RDONLY | os.O_NONBLOCK)
            abertos[fd] = c
        except OSError:
            continue
    if not abertos:
        return None
    try:
        import time
        fim = time.monotonic() + segundos
        while time.monotonic() < fim:
            prontos, _, _ = select.select(list(abertos), [], [], max(0.1, fim - time.monotonic()))
            for fd in prontos:
                dados = os.read(fd, 24 * 32)
                for i in range(0, len(dados) - 23, 24):
                    _sec, _usec, tipo, _codigo, valor = struct.unpack("llHHi", dados[i:i + 24])
                    if tipo == 1 and valor == 1:  # EV_KEY, apertado
                        return abertos[fd]
        return None
    finally:
        for fd in abertos:
            os.close(fd)


# Calibração do painel: a fiação TM é sequencial (terminal 1 na posição 1,
# 2 na 2...), mas o mapeamento de fábrica do Batocera para a DragonRise
# põe x/a/b/y nos botões 0-3 e nem mapeia l/r — sem calibração, todos os
# jogos pareceriam trocados. O TM OS já sai com o mapeamento TM para a
# fiação sequencial; a calibração guiada corrige qualquer desvio (ficha e
# start em outros terminais, por exemplo) apertando os botões na ordem.
GUID_DRAGONRISE = "03000000790000000600000010010000"
# Entrada TM para a DragonRise com fiação sequencial: posição 1-6 nos
# botões 0-5 (y x l b a r), ficha no botão 8 e start no 9 (terminais 9/10).
ES_INPUT_TM_DRAGONRISE = [
    ("y", "button", 0, 1, 288), ("x", "button", 1, 1, 289),
    ("l", "button", 2, 1, 290), ("b", "button", 3, 1, 291),
    ("a", "button", 4, 1, 292), ("r", "button", 5, 1, 293),
    ("l2", "button", 6, 1, 294), ("r2", "button", 7, 1, 295),
    ("select", "button", 8, 1, 296), ("start", "button", 9, 1, 297),
    ("hotkey", "button", 8, 1, 296),
    ("pageup", "button", 2, 1, 290), ("pagedown", "button", 5, 1, 293),
    ("up", "hat", 0, 1, 16), ("right", "hat", 0, 2, 16),
    ("down", "hat", 0, 4, 16), ("left", "hat", 0, 8, 16),
    ("joystick1left", "axis", 0, -1, 0), ("joystick1up", "axis", 1, -1, 1),
]
PASSOS_CALIBRACAO = [
    ("y", "posição 1 (cima, esquerda)"), ("x", "posição 2 (cima, meio)"),
    ("l", "posição 3 (cima, direita)"), ("b", "posição 4 (baixo, esquerda)"),
    ("a", "posição 5 (baixo, meio)"), ("r", "posição 6 (baixo, direita)"),
    ("select", "botão de FICHA"), ("start", "botão START"),
    ("up", "manete para CIMA"), ("down", "manete para BAIXO"),
    ("left", "manete para a ESQUERDA"), ("right", "manete para a DIREITA"),
]


def _guid_sdl(controle):
    if controle["vid"] == "0079" and controle["pid"] == "0006":
        return GUID_DRAGONRISE
    vid = (controle["vid"] or "0000").zfill(4)
    pid = (controle["pid"] or "0000").zfill(4)
    return f"03000000{vid}0000{pid}0000000000000000"


def _evento_combina(nome_passo, entrada):
    tipo, id_, valor, _codigo = entrada
    if nome_passo not in ("up", "down", "left", "right"):
        return tipo == "button"
    if tipo == "button":
        return True
    esperado = {"up": (("axis", 1, -1), ("hat", 0, 1)), "down": (("axis", 1, 1), ("hat", 0, 4)),
                "left": (("axis", 0, -1), ("hat", 0, 8)), "right": (("axis", 0, 1), ("hat", 0, 2))}[nome_passo]
    return (tipo, id_, valor) in esperado


def detectar_evento(segundos=25, nome_passo=None):
    """Espera um aperto/movimento e devolve (controle, entrada ES) ou None."""
    import select
    import struct
    import time
    controles = listar_controles()
    abertos = {}
    for c in controles:
        try:
            abertos[os.open(DEV_INPUT / c["evento"], os.O_RDONLY | os.O_NONBLOCK)] = c
        except OSError:
            continue
    if not abertos:
        return None
    try:
        fim = time.monotonic() + segundos
        while time.monotonic() < fim:
            prontos, _, _ = select.select(list(abertos), [], [], max(0.1, fim - time.monotonic()))
            for fd in prontos:
                dados = os.read(fd, 24 * 32)
                for i in range(0, len(dados) - 23, 24):
                    _sec, _usec, tipo, codigo, valor = struct.unpack("llHHi", dados[i:i + 24])
                    controle = abertos[fd]
                    entrada = None
                    if tipo == 1 and valor == 1:  # EV_KEY
                        botao = codigo - 0x120 if codigo >= 0x120 else codigo - 0x100
                        entrada = ("button", max(botao, 0), 1, codigo)
                    elif tipo == 3 and codigo in (16, 17) and valor != 0:  # chapéu (hat)
                        mascara = {16: {1: 2, -1: 8}, 17: {1: 4, -1: 1}}[codigo][1 if valor > 0 else -1]
                        entrada = ("hat", 0, mascara, 16)
                    elif tipo == 3 and codigo in (0, 1, 3, 4):  # eixo analógico
                        if valor <= 32 or valor <= -16000:
                            entrada = ("axis", codigo, -1, codigo)
                        elif valor >= 224 or valor >= 16000:
                            entrada = ("axis", codigo, 1, codigo)
                    if entrada and (nome_passo is None or _evento_combina(nome_passo, entrada)):
                        return controle, entrada
        return None
    finally:
        for fd in abertos:
            os.close(fd)


def _escrever_es_input(controle, entradas):
    """Grava/substitui a entrada do controle no es_input.cfg da máquina."""
    import xml.etree.ElementTree as ET
    caminho = USERDATA / "system" / "configs" / "emulationstation" / "es_input.cfg"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if caminho.exists():
        try:
            arvore = ET.parse(caminho)
            raiz = arvore.getroot()
        except ET.ParseError:
            raiz = ET.Element("inputList")
            arvore = ET.ElementTree(raiz)
    else:
        raiz = ET.Element("inputList")
        arvore = ET.ElementTree(raiz)
    guid = _guid_sdl(controle)
    for filho in list(raiz):
        if filho.tag == "inputConfig" and filho.get("deviceGUID") == guid:
            raiz.remove(filho)
    config = ET.SubElement(raiz, "inputConfig")
    config.set("type", "joystick")
    config.set("deviceName", controle["nome"])
    config.set("deviceGUID", guid)
    for nome, tipo, id_, valor, codigo in entradas:
        entrada = ET.SubElement(config, "input")
        entrada.set("name", nome)
        entrada.set("type", tipo)
        entrada.set("id", str(id_))
        entrada.set("value", str(valor))
        entrada.set("code", str(codigo))
    try:
        ET.indent(arvore, space="\t")
    except Exception:
        pass
    arvore.write(caminho, encoding="utf-8", xml_declaration=True)
    return caminho


def _entradas_da_calibracao(mapa):
    """Entradas ES a partir do mapa calibrado {nome: (tipo, id, valor, código)}."""
    entradas = [(nome, tipo, id_, valor, codigo) for nome, (tipo, id_, valor, codigo) in mapa.items()]
    if "select" in mapa:
        entradas.append(("hotkey",) + mapa["select"])
    if "l" in mapa:
        entradas.append(("pageup",) + mapa["l"])
    if "r" in mapa:
        entradas.append(("pagedown",) + mapa["r"])
    return entradas


def _aplicar_calibracao_padrao(cfg):
    """Sem calibração salva, instala o mapeamento TM da fiação sequencial."""
    if not USERDATA.is_dir() or cfg.get("calibracao"):
        return
    for c in listar_controles():
        if c["vid"] == "0079" and c["pid"] == "0006":
            _escrever_es_input(c, ES_INPUT_TM_DRAGONRISE)
            return


def _aplicar_jogadores(cfg):
    """Fixa P1/P2 no RetroArch, no cardápio e nas regras udev da máquina."""
    if not USERDATA.is_dir():
        return []
    atribuidos = jogadores_atribuidos(cfg)
    if not atribuidos:
        return []
    indices = indices_jogadores(cfg)
    controles = listar_controles()
    restantes = [c["ra_index"] for c in controles
                 if c["ra_index"] not in {v[0] for v in indices.values()}]
    ajustes = {}
    for sistema in ("fbneo", "neogeo", "mame"):
        ajustes[f"{sistema}.retroarch.input_player1_joypad_index"] = str(indices[1][0])
        ajustes[f"{sistema}.retroarch.input_player2_joypad_index"] = str(indices[2][0])
        if restantes:
            ajustes[f"{sistema}.retroarch.input_player3_joypad_index"] = str(restantes[0])
        if len(restantes) > 1:
            ajustes[f"{sistema}.retroarch.input_player4_joypad_index"] = str(restantes[1])
    _mesclar_batocera_conf(ajustes)
    # Cardápio (EmulationStation): nome e caminho físico por jogador.
    es_chaves = {}
    for jogador, c in atribuidos.items():
        es_chaves[f"INPUT P{jogador}NAME"] = c["nome"]
        es_chaves[f"INPUT P{jogador}PATH"] = c["porta"]
    if es_chaves:
        _mesclar_es_settings(es_chaves)
    # Regra udev: nome estável por porta física (/dev/input/tm-p1, tm-p2).
    linhas = ["# TM ArcaHit — jogadores fixos por porta física"]
    for jogador, c in sorted(atribuidos.items()):
        if c["serial"]:
            linhas.append(f'SUBSYSTEM=="input", ATTRS{{serial}}=="{c["serial"]}", '
                          f'SYMLINK+="input/tm-p{jogador}", ENV{{TM_PLAYER}}="{jogador}"')
        else:
            porta = c["porta"].replace("/sys/devices/", "")
            linhas.append(f'SUBSYSTEM=="input", DEVPATH=="*{porta}*", '
                          f'SYMLINK+="input/tm-p{jogador}", ENV{{TM_PLAYER}}="{jogador}"')
    regra = "\n".join(linhas) + "\n"
    destino_userdata = USERDATA / "system" / "udev" / "rules.d" / "99-tm-jogadores.rules"
    destino_userdata.parent.mkdir(parents=True, exist_ok=True)
    destino_userdata.write_text(regra, encoding="utf-8")
    try:
        Path("/etc/udev/rules.d/99-tm-jogadores.rules").write_text(regra, encoding="utf-8")
        subprocess.run(["udevadm", "control", "--reload-rules"], timeout=10, capture_output=True)
        subprocess.run(["udevadm", "trigger", "--subsystem-match=input"], timeout=10, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        pass
    return [f"jogador {j}: {c['nome']} (porta {c['porta']})" for j, c in sorted(atribuidos.items())]


# --------------------------------------------------------------------------
# Scan
# --------------------------------------------------------------------------

def montar_entrada(arquivo: Path, indice, cfg):
    shortname = arquivo.stem.lower()
    entry = indice.get(shortname)
    recomendado, motivo = recomendar(shortname, entry)
    override = cfg["jogos"].get(shortname, {})
    emulador = override.get("emulador") or recomendado
    bios = None
    if eh_neogeo(entry) and emulador != "ignorar":
        bios = override.get("bios") or cfg["globais"].get("neogeo_bios", "MVS_EUR")
    familia = (override.get("botoes", {}) or {}).get("familia") or familia_padrao(shortname, entry)
    entrada = {
        "arquivo": arquivo.name,
        "caminho": str(arquivo),
        "shortname": shortname,
        "titulo": entry["titulo"] if entry else shortname,
        "hardware": entry["hardware"] if entry else "desconhecido",
        "ano": entry["ano"] if entry else "",
        "fbneo": bool(entry) and "NW" not in entry["status"].upper(),
        "fbneo_status": entry["status"] if entry else "ausente",
        "recomendado": recomendado,
        "motivo": motivo,
        "emulador": emulador,
        "bios_neogeo": bios,
        "familia_botoes": familia,
        "perfil_botoes": None,
    }
    _fam, perfil, _mapa, _controle = resolver_botoes(entrada, cfg)
    entrada["perfil_botoes"] = perfil
    return entrada


def pasta_roms():
    cfg = carregar_config()
    gravada = cfg["caminhos"].get("roms_dir")
    if gravada and Path(gravada).is_dir():
        return Path(gravada)
    if (USERDATA / "roms").is_dir():
        return USERDATA / "roms"
    pasta = BASE / "roms"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _salvar_uploads(handler):
    """Recebe os .zip/.7z do formulário e grava na pasta de ROMs."""
    tipo = handler.headers.get("Content-Type", "")
    if "multipart/form-data" not in tipo or "boundary=" not in tipo:
        return []
    fronteira = tipo.split("boundary=", 1)[1].strip().strip('"').encode()
    tamanho = int(handler.headers.get("Content-Length", 0))
    if tamanho <= 0 or tamanho > 4 * 1024 * 1024 * 1024:
        return []
    import tempfile
    destino = pasta_roms()
    salvos = []
    with tempfile.TemporaryFile() as tmp:
        restante = tamanho
        while restante > 0:
            bloco = handler.rfile.read(min(1024 * 1024, restante))
            if not bloco:
                break
            tmp.write(bloco)
            restante -= len(bloco)
        tmp.seek(0)
        dados = tmp.read()
    marcador = b"--" + fronteira
    for parte in dados.split(marcador):
        if b'filename="' not in parte:
            continue
        cabecalho, _, conteudo = parte.partition(b"\r\n\r\n")
        nome_bruto = cabecalho.split(b'filename="', 1)[1].split(b'"', 1)[0].decode("utf-8", "replace")
        nome = Path(nome_bruto).name
        if not nome or Path(nome).suffix.lower() not in (".zip", ".7z"):
            continue
        if conteudo.endswith(b"\r\n"):
            conteudo = conteudo[:-2]
        (destino / nome).write_bytes(conteudo)
        salvos.append(nome)
    return salvos


def cmd_scan(args):
    if not args.pasta:
        cfg_tmp = carregar_config()
        padrao = BASE / "roms"
        args.pasta = str(padrao if padrao.is_dir() else cfg_tmp["caminhos"].get("roms_dir") or padrao)
    pasta = Path(args.pasta).expanduser()
    if not pasta.is_dir():
        print(f"Pasta não encontrada: {pasta}")
        return 1
    cfg = carregar_config()
    cfg["caminhos"]["roms_dir"] = str(pasta)
    salvar_config(cfg)
    indice = carregar_gamelist()
    arquivos = sorted([p for p in pasta.rglob("*") if p.suffix.lower() in (".zip", ".7z")])
    catalogo = [montar_entrada(p, indice, cfg) for p in arquivos]
    salvar_catalogo(catalogo)
    print(f"Scan pronto: {len(catalogo)} arquivo(s) em {pasta}")
    print(f"Base FBNeo: {len(indice)} jogos conhecidos.")
    imprimir_catalogo(catalogo)
    return 0


def imprimir_catalogo(catalogo):
    if not catalogo:
        print("Catálogo vazio. Rode: python3 arcahit.py scan <pasta das roms>")
        return
    print()
    print(f"{'ARQUIVO':<22} {'EMULADOR':<9} {'BIOS':<10} JOGO")
    print("-" * 90)
    for j in catalogo:
        bios = j["bios_neogeo"] or "-"
        print(f"{j['arquivo']:<22} {j['emulador']:<9} {bios:<10} {j['titulo']}")
    print()
    print("Detalhes e motivos: python3 arcahit.py list --detalhes")


def cmd_list(args):
    catalogo = carregar_catalogo()
    if not args.detalhes:
        imprimir_catalogo(catalogo)
        return 0
    for j in catalogo:
        print(f"{j['arquivo']} — {j['titulo']}")
        print(f"  hardware: {j['hardware']}  |  FBNeo: {'sim' if j['fbneo'] else 'não'} ({j['fbneo_status']})")
        print(f"  recomendado: {j['recomendado']}  |  escolhido: {j['emulador']}" +
              (f"  |  BIOS Neo Geo: {j['bios_neogeo']}" if j["bios_neogeo"] else ""))
        if j["emulador"] != "ignorar":
            familia, perfil, mapa, controle = resolver_botoes(j, carregar_config())
            print(f"  botões: {perfil} ({resumo_mapa(mapa, controle)})")
        print(f"  motivo: {j['motivo']}")
    return 0


# --------------------------------------------------------------------------
# Configurar
# --------------------------------------------------------------------------

def achar_jogo(catalogo, nome):
    nome = nome.lower()
    for j in catalogo:
        if j["arquivo"].lower() == nome or j["shortname"] == nome:
            return j
    return None


def cmd_set(args):
    cfg = carregar_config()
    catalogo = carregar_catalogo()
    jogo = achar_jogo(catalogo, args.rom)
    shortname = jogo["shortname"] if jogo else Path(args.rom).stem.lower()
    cfg["jogos"].setdefault(shortname, {})["emulador"] = args.emulador
    salvar_config(cfg)
    if jogo:
        jogo["emulador"] = args.emulador
        salvar_catalogo(catalogo)
    print(f"{shortname}: emulador definido para {args.emulador}")
    return 0


def cmd_bios(args):
    cfg = carregar_config()
    if args.global_:
        cfg["globais"]["neogeo_bios"] = args.bios
        salvar_config(cfg)
        catalogo = carregar_catalogo()
        for j in catalogo:
            if j["bios_neogeo"] and not cfg["jogos"].get(j["shortname"], {}).get("bios"):
                j["bios_neogeo"] = args.bios
        salvar_catalogo(catalogo)
        print(f"BIOS Neo Geo global: {args.bios} ({BIOS_LABEL[args.bios]})")
        return 0
    catalogo = carregar_catalogo()
    jogo = achar_jogo(catalogo, args.rom)
    if not jogo:
        print(f"Jogo não encontrado no catálogo: {args.rom}. Rode o scan antes.")
        return 1
    if not jogo["bios_neogeo"]:
        print(f"{jogo['arquivo']} não é Neo Geo; BIOS não se aplica.")
        return 1
    cfg["jogos"].setdefault(jogo["shortname"], {})["bios"] = args.bios
    salvar_config(cfg)
    jogo["bios_neogeo"] = args.bios
    salvar_catalogo(catalogo)
    print(f"{jogo['arquivo']}: BIOS Neo Geo = {args.bios} ({BIOS_LABEL[args.bios]})")
    return 0


# --------------------------------------------------------------------------
# Lançar
# --------------------------------------------------------------------------

def dir_remaps_retroarch(cfg):
    """Pasta de remaps do RetroArch nesta máquina (para o lançamento direto)."""
    if cfg["caminhos"].get("retroarch_config_dir"):
        return Path(cfg["caminhos"]["retroarch_config_dir"]) / "remaps"
    cam = caminhos_resolvidos(cfg)
    ra = Path(cam["retroarch"])
    if ra.parent != Path("."):
        return ra.parent / "config" / "remaps"
    return EXPORT_DIR / "retroarch" / "config" / "remaps"


def escrever_botoes_launch(jogo, cfg):
    """Grava o remapeamento de botões do jogo para o lançamento direto.

    RetroArch: .rmp na pasta de remaps do core. MAME standalone: ctrlr do
    ArcaHit em DATA_DIR/mame-ctrlr (o comando passa -ctrlrpath/-ctrlr).
    Retorna o caminho gravado ou None.
    """
    if jogo["emulador"] == "fbneo":
        destino = dir_remaps_retroarch(cfg) / "FinalBurn Neo" / f"{jogo['shortname']}.rmp"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(gerar_rmp(jogo, cfg, "fbneo"), encoding="utf-8")
        return destino
    if jogo["emulador"] == "mame":
        cam = caminhos_resolvidos(cfg)
        if cam.get("mame_modo") == "libretro":
            destino = dir_remaps_retroarch(cfg) / "MAME" / f"{jogo['shortname']}.rmp"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(gerar_rmp(jogo, cfg, "mame"), encoding="utf-8")
            return destino
        destino = DATA_DIR / "mame-ctrlr" / f"tm-{jogo['shortname']}.cfg"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(gerar_ctrlr_mame(jogo, cfg), encoding="utf-8")
        return destino
    return None


def comando_launch(jogo, cfg):
    cam = caminhos_resolvidos(cfg)
    rom = jogo["caminho"]
    if jogo["emulador"] == "fbneo":
        return [cam["retroarch"], "-L", cam["fbneo_core"], rom]
    if jogo["emulador"] == "mame":
        if cam.get("mame_modo") == "libretro":
            return [cam["retroarch"], "-L", cam["mame_libretro_core"], rom]
        return [cam["mame"], jogo["shortname"], "-rompath", cam["roms_dir"] or str(Path(rom).parent),
                "-ctrlrpath", str(DATA_DIR / "mame-ctrlr"), "-ctrlr", f"tm-{jogo['shortname']}"]
    return None


def info_moeda(jogo):
    """O que o serviço Pix deve injetar para creditar ficha neste jogo."""
    if jogo["emulador"] == "fbneo":
        return {
            "emulador": "fbneo",
            "acao_moeda": "RETRO_DEVICE_ID_JOYPAD_SELECT",
            "tecla_padrao_retroarch": "RShift (conferir o mapeamento na máquina)",
            "obs": "No FBNeo a moeda é o botão Select do controle libretro (retro_input.cpp).",
        }
    if jogo["emulador"] == "mame":
        return {
            "emulador": "mame",
            "acao_moeda": "coin1/coin2",
            "tecla_padrao_retroarch": "5 (jogador 1), 6 (jogador 2) no padrão MAME",
            "obs": "No MAME a moeda é a tecla de coin (padrão 5/6/7/8 por jogador).",
        }
    return {"emulador": jogo["emulador"], "obs": "Sem lançamento (BIOS ou fora do escopo)."}


def escrever_opt_neogeo(jogo, cfg, destino_dir=None):
    """Gera o .opt do RetroArch com a BIOS Neo Geo escolhida para o jogo."""
    if not jogo["bios_neogeo"]:
        return None
    destino = Path(destino_dir) if destino_dir else (EXPORT_DIR / "retroarch" / "config" / "FBNeo")
    destino.mkdir(parents=True, exist_ok=True)
    opt = destino / f"{jogo['shortname']}.opt"
    opt.write_text(f'fbneo-neogeo-mode = "{jogo["bios_neogeo"]}"\n', encoding="utf-8")
    return opt


def cmd_launch(args):
    cfg = carregar_config()
    catalogo = carregar_catalogo()
    jogo = achar_jogo(catalogo, args.rom)
    if not jogo:
        print(f"Jogo não encontrado no catálogo: {args.rom}. Rode o scan antes.")
        return 1
    cmd = comando_launch(jogo, cfg)
    if cmd is None:
        print(f"{jogo['arquivo']}: nada para lançar ({jogo['motivo']})")
        return 1
    opt = escrever_opt_neogeo(jogo, cfg, cfg["caminhos"].get("retroarch_config_dir") or None)
    botoes = escrever_botoes_launch(jogo, cfg)
    familia, perfil, mapa, controle = resolver_botoes(jogo, cfg)
    print(f"Jogo: {jogo['titulo']} ({jogo['arquivo']})")
    print(f"Emulador: {jogo['emulador']}" + (f" | BIOS Neo Geo: {jogo['bios_neogeo']}" if jogo["bios_neogeo"] else ""))
    print(f"Botões ({CONTROLES[controle]}): {perfil} ({resumo_mapa(mapa, controle)})")
    exibicao = subprocess.list2cmdline(cmd) if os.name == "nt" else shlex.join(cmd)
    print(f"Comando: {exibicao}")
    if opt:
        print(f"Opções do core: {opt}")
    if botoes:
        print(f"Remapeamento de botões: {botoes}")
    moeda = info_moeda(jogo)
    print(f"Ficha/moeda neste emulador: {moeda['acao_moeda']} — {moeda['tecla_padrao_retroarch']}")
    if args.dry_run:
        print("(dry-run: nada foi executado)")
        return 0
    binario = shutil.which(cmd[0]) or (cmd[0] if Path(cmd[0]).exists() else None)
    if not binario:
        print(f"Binário não encontrado nesta máquina: {cmd[0]}.")
        print("Os emuladores ainda não estão instalados. Abra o ArcaHit e clique em")
        print("'Instalar emuladores' na página, ou rode: ArcaHit.exe preparar")
        return 1
    print("Lançando...")
    return subprocess.call(cmd)


def cmd_botoes(args):
    """Mostra ou define família/perfil de botões de um jogo."""
    cfg = carregar_config()
    catalogo = carregar_catalogo()
    jogo = achar_jogo(catalogo, args.rom)
    if not jogo:
        print(f"Jogo não encontrado no catálogo: {args.rom}. Rode o scan antes.")
        return 1
    botoes_cfg = cfg["jogos"].setdefault(jogo["shortname"], {}).setdefault("botoes", {})
    if args.familia:
        botoes_cfg["familia"] = args.familia
        jogo["familia_botoes"] = args.familia
        botoes_cfg.pop("mapa", None)
        botoes_cfg.pop("perfil", None)
    perfil_pedido = " ".join(args.perfil).strip()
    if perfil_pedido:
        familia = botoes_cfg.get("familia") or jogo.get("familia_botoes") or "generico4"
        controle = controle_da_maquina(cfg)
        perfis = perfis_disponiveis(cfg, familia, controle)
        achado = next((n for n in perfis if n.lower() == perfil_pedido.lower()), None)
        if not achado:
            print(f"Perfil não encontrado para a família {familia} ({CONTROLES[controle]}). Perfis disponíveis:")
            for nome, mapa in perfis.items():
                print(f"  - {nome}  ({resumo_mapa(mapa, controle)})")
            print("Para um mapa próprio, use o editor de botões na página web (arcahit web).")
            return 1
        botoes_cfg["perfil"] = achado
        botoes_cfg.pop("mapa", None)
    salvar_config(cfg)
    familia, perfil, mapa, controle = resolver_botoes(jogo, cfg)
    jogo["familia_botoes"] = familia
    jogo["perfil_botoes"] = perfil
    salvar_catalogo(catalogo)
    print(f"{jogo['arquivo']}: família {familia} ({FAMILIAS_BOTOES[familia]['rotulo']})")
    print(f"  perfil: {perfil}")
    print(f"  controle da máquina: {CONTROLES[controle]}")
    print(f"  mapa: {resumo_mapa(mapa, controle)}")
    print("  Vale no próximo Aplicar no cardápio (ou launch). Troque o controle com: arcahit controle <tipo>")
    return 0


def cmd_controle(args):
    """Mostra ou define o tipo de controle da máquina (painel ou gamepad)."""
    cfg = carregar_config()
    if args.tipo:
        cfg["globais"]["controle"] = args.tipo
        salvar_config(cfg)
        print(f"Controle da máquina: {CONTROLES[args.tipo]}")
        print("Os perfis de botões e os remapeamentos passam a usar este controle no próximo Aplicar/launch.")
        if args.tipo != "painel6":
            print("Controle com fio: ligue no USB. Sem fio: pareie pelo Bluetooth no menu do sistema (desbloqueie o quiosque com o código TM) e configure o controle uma vez no menu de controles; depois ele é reconhecido sozinho.")
    else:
        print(f"Controle da máquina: {CONTROLES[controle_da_maquina(cfg)]}")
        print("Opções: " + ", ".join(f"{k} ({v})" for k, v in CONTROLES.items()))
    return 0


def cmd_jogadores(args):
    """Jogadores 1 e 2: mostra, detecta (aperto de botão), inverte ou limpa."""
    cfg = carregar_config()
    if args.limpar:
        cfg["jogadores"] = {}
        salvar_config(cfg)
        print("Atribuição de jogadores limpa. Rode a detecção para fixar de novo.")
        return 0
    if args.inverter:
        aprendidos = cfg.get("jogadores", {}) or {}
        if aprendidos.get("1") and aprendidos.get("2"):
            aprendidos["1"], aprendidos["2"] = aprendidos["2"], aprendidos["1"]
            cfg["jogadores"] = aprendidos
            salvar_config(cfg)
            print("Jogadores invertidos.")
        else:
            print("Ainda não há detecção salva. Rode: arcahit jogadores --detectar")
            return 1
    if args.detectar:
        controles = listar_controles()
        if not controles:
            print("Nenhum controle/encoder detectado nesta máquina.")
            return 1
        aprendidos = {}
        for jogador in (1, 2):
            print(f"Aperte qualquer botão do JOGADOR {jogador} (30 segundos)...")
            achado = detectar_aperto(30, excluir=set(aprendidos.values()))
            if not achado:
                print("Nenhum aperto detectado. Confira os cabos e tente de novo.")
                return 1
            aprendidos[str(jogador)] = achado["chave"]
            print(f"  Jogador {jogador}: {achado['nome']} (porta {achado['porta']})")
        cfg["jogadores"] = aprendidos
        salvar_config(cfg)
        print("Jogadores aprendidos e salvos.")
    controles = listar_controles()
    if not controles:
        print("Nenhum controle/encoder detectado nesta máquina (a detecção roda no TM OS, com as placas ligadas).")
        return 0
    atribuidos = jogadores_atribuidos(cfg)
    indices = indices_jogadores(cfg)
    print("Controles ligados (ordem do RetroArch):")
    for c in controles:
        jogador = next((j for j, a in atribuidos.items() if a["chave"] == c["chave"]), None)
        rotulo = f"JOGADOR {jogador}" if jogador else "sem atribuição"
        print(f"  [{c['ra_index']}] {c['nome']} — porta {c['porta']}"
              + (f", série {c['serial']}" if c["serial"] else ", sem número de série")
              + f" — {rotulo} (MAME: JOYCODE_{c['js'] + 1})")
    if atribuidos:
        print(f"Fixos: jogador 1 = índice {indices[1][0]}, jogador 2 = índice {indices[2][0]}. "
              "Vale no próximo Aplicar no cardápio.")
    else:
        print("Sem detecção salva: rode arcahit jogadores --detectar e aperte os botões dos dois lados.")
    return 0


def cmd_calibrar(args):
    """Calibração guiada do painel: aperte cada posição na ordem pedida."""
    cfg = carregar_config()
    if args.reiniciar:
        cfg.pop("calibracao", None)
        cfg.pop("calibracao_andamento", None)
        salvar_config(cfg)
        print("Calibração apagada. O mapeamento TM da fiação sequencial volta no próximo Aplicar.")
        return 0
    controles = listar_controles()
    if not controles:
        print("Nenhum controle/encoder detectado nesta máquina.")
        return 1
    mapa = {}
    controle = None
    print("Calibração do painel de 6 botões — aperte na ordem, no jogador 1:")
    for nome, rotulo in PASSOS_CALIBRACAO:
        print(f"  Aperte: {rotulo} (30 segundos)...")
        achado = detectar_evento(30, nome_passo=nome)
        if not achado:
            print("  Nada detectado. Calibração cancelada, nada foi gravado.")
            return 1
        controle, entrada = achado
        mapa[nome] = list(entrada)
        print(f"    ok: {entrada[0]} {entrada[1]}")
    cfg["calibracao"] = {"controle": controle["chave"], "mapa": mapa}
    salvar_config(cfg)
    if USERDATA.is_dir():
        _escrever_es_input(controle, _entradas_da_calibracao({k: tuple(v) for k, v in mapa.items()}))
        print("Calibração gravada no cardápio. Reinicie o cardápio (Aplicar) e rode o teste de 5 minutos da folha.")
    else:
        print("Calibração salva (fora do TM OS; ela é instalada no Aplicar).")
    return 0


# Sistema (operador): Wi-Fi, áudio e energia pelas ferramentas do Batocera.
def _rodar(comando, timeout=25):
    import shutil
    import subprocess
    if not shutil.which(comando[0]):
        return None
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception:
        return None


def wifi_status():
    conectado = _rodar(["batocera-wifi", "connected"], timeout=10)
    ip = _rodar(["hostname", "-I"], timeout=5)
    return {"conectado": conectado or "", "ip": (ip or "").split()[0] if ip else ""}


def wifi_redes():
    saida = _rodar(["batocera-wifi", "scanlist"], timeout=30)
    if saida is None:
        return None
    return [linha.strip() for linha in saida.splitlines() if linha.strip()]


def wifi_conectar(ssid, senha):
    return _rodar(["batocera-wifi", "enable", ssid, senha or "", "BR"], timeout=40) is not None


def wifi_desconectar():
    return _rodar(["batocera-wifi", "disable"], timeout=20) is not None


def audio_volume():
    saida = _rodar(["batocera-audio", "getSystemVolume"], timeout=10)
    try:
        return int(float(saida))
    except (TypeError, ValueError):
        return None


def audio_definir_volume(valor):
    return _rodar(["batocera-audio", "setSystemVolume", str(max(0, min(100, int(valor))))], timeout=10) is not None


def audio_mudo(alternar=True):
    return _rodar(["batocera-audio", "setSystemVolume", "mute-toggle"], timeout=10) is not None


def audio_saidas():
    saida = _rodar(["batocera-audio", "list"], timeout=10)
    if saida is None:
        return []
    saidas = []
    for linha in saida.splitlines():
        partes = linha.split("\t")
        if len(partes) >= 2:
            saidas.append((partes[0].strip(), partes[1].strip()))
    return saidas


def audio_definir_saida(saida_id):
    return _rodar(["batocera-audio", "set", saida_id], timeout=15) is not None


def cmd_wifi(args):
    if args.acao == "listar":
        redes = wifi_redes()
        if redes is None:
            print("batocera-wifi não encontrado (fora do TM OS?).")
            return 1
        print("Redes Wi-Fi encontradas:")
        for rede in redes:
            print(f"  {rede}")
        return 0
    if args.acao == "conectar":
        if not args.ssid:
            print("Uso: arcahit wifi conectar <SSID> [senha]")
            return 1
        ok = wifi_conectar(args.ssid, args.senha or "")
        print(f"Wi-Fi '{args.ssid}': {'conectando (aguarde alguns segundos)' if ok else 'falhou'}")
        return 0 if ok else 1
    if args.acao == "desconectar":
        ok = wifi_desconectar()
        print("Wi-Fi desligado." if ok else "Falhou ao desligar o Wi-Fi.")
        return 0 if ok else 1
    estado = wifi_status()
    print(f"Wi-Fi conectado: {estado['conectado'] or 'nenhum'}")
    print(f"IP da máquina: {estado['ip'] or 'sem rede'}")
    return 0


def cmd_volume(args):
    if args.valor:
        if args.valor == "mudo":
            audio_mudo()
            print("Mudo alternado.")
            return 0
        try:
            valor = int(args.valor)
        except ValueError:
            print("Uso: arcahit volume [0-100|mudo]")
            return 1
        audio_definir_volume(valor)
        print(f"Volume definido para {valor}%.")
        return 0
    atual = audio_volume()
    print(f"Volume atual: {atual if atual is not None else 'indisponível (fora do TM OS?)'}")
    return 0


def cmd_sistema(args):
    estado = wifi_status()
    volume = audio_volume()
    print("TM OS — sistema do operador")
    print(f"  Wi-Fi: {estado['conectado'] or 'não conectado'}")
    print(f"  IP: {estado['ip'] or 'sem rede'} (página do ArcaHit: http://{estado['ip'] or 'IP'}:8765)")
    print(f"  Volume: {volume if volume is not None else 'indisponível'}")
    print("  Gerenciador de arquivos: teclado + código TM para desbloquear, depois F1.")
    return 0


def cmd_pix_info(args):
    catalogo = carregar_catalogo()
    jogo = achar_jogo(catalogo, args.rom)
    if not jogo:
        print(json.dumps({"erro": f"jogo não encontrado: {args.rom}"}, ensure_ascii=False))
        return 1
    info = info_moeda(jogo)
    info.update({"arquivo": jogo["arquivo"], "titulo": jogo["titulo"], "bios_neogeo": jogo["bios_neogeo"]})
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


# --------------------------------------------------------------------------
# Exportar (catálogo HTML, .opt do RetroArch, comandos, gamelist Batocera)
# --------------------------------------------------------------------------

def badge(emulador):
    cores = {"fbneo": "#1f9d55", "mame": "#2563eb", "ignorar": "#6b7280"}
    rotulos = {"fbneo": "FBNeo", "mame": "MAME", "ignorar": "—"}
    return f'<span style="background:{cores.get(emulador, "#333")};color:#fff;padding:2px 10px;border-radius:10px;font-size:12px">{rotulos.get(emulador, emulador)}</span>'


def _celula_botoes(j, cfg):
    """Célula de botões do jogo: família, perfil e editor botão a botão."""
    familia, perfil, mapa, controle = resolver_botoes(j, cfg)
    fam = FAMILIAS_BOTOES[familia]
    fam_op = "".join(
        f'<option value="{f}"{" selected" if f == familia else ""}>{html.escape(d["rotulo"])}</option>'
        for f, d in FAMILIAS_BOTOES.items())
    perfis = perfis_disponiveis(cfg, familia, controle)
    perfil_op = "".join(
        f'<option value="{html.escape(n)}"{" selected" if n == perfil else ""}>{html.escape(n)}</option>'
        for n in perfis)
    perfil_op += f'<option value="personalizado"{" selected" if perfil == "personalizado" else ""}>Personalizado (editar abaixo)</option>'
    if controle == "painel6":
        alvos = [(PAINEL_RETROPAD[p], ROTULOS_CONTROLE[controle][p]) for p in range(1, 7)]
        ajuda = "Painel: 1 2 3 em cima, 4 5 6 embaixo."
    else:
        alvos = list(ROTULOS_CONTROLE[controle].items())
        ajuda = "Controle: botões de face, ombros e gatilhos do controle da máquina."
    editores = []
    for botao in fam["botoes"]:
        atual = mapa.get(botao, "")
        op = '<option value="">—</option>' + "".join(
            f'<option value="{r}"{" selected" if r == atual else ""}>{html.escape(rot)}</option>' for r, rot in alvos)
        editores.append(f'<label>{html.escape(botao)} <select name="btn_{j["shortname"]}_{html.escape(botao)}">{op}</select></label>')
    resumo = resumo_mapa(mapa, controle) or "sem mapa"
    return (
        f'<select name="fam_{j["shortname"]}">{fam_op}</select><br>'
        f'<select name="perfil_{j["shortname"]}">{perfil_op}</select>'
        f'<details><summary><small>editar botões ({html.escape(resumo)})</small></summary>'
        f'<div style="margin:6px 0">{" ".join(editores)}</div>'
        f'<label><small>salvar como perfil:</small> <input name="novoperfil_{j["shortname"]}" placeholder="nome do perfil" style="background:#141a29;color:#fff;border:1px solid #3a4a6b;padding:5px;border-radius:6px"></label>'
        f'<br><small>{ajuda} Para editar, escolha "Personalizado" (ou salve como perfil novo) e clique em Salvar. Trocou a família? Salve e a lista de botões dela aparece.</small>'
        f'</details>')


def gerar_html(catalogo, interativo=False, cfg=None):
    cfg = cfg or carregar_config()
    linhas = []
    for j in catalogo:
        if interativo:
            opcoes = "".join(
                f'<option value="{e}"{" selected" if j["emulador"] == e else ""}>{e}</option>'
                for e in ("fbneo", "mame", "ignorar"))
            emu_cell = f'<select name="emu_{j["shortname"]}">{opcoes}</select>'
            if j["bios_neogeo"]:
                bios_op = "".join(
                    f'<option value="{b}"{" selected" if j["bios_neogeo"] == b else ""}>{b}</option>'
                    for b in BIOS_NEOGEO)
                bios_cell = f'<select name="bios_{j["shortname"]}">{bios_op}</select>'
            else:
                bios_cell = "-"
            botoes_cell = _celula_botoes(j, cfg) if j["emulador"] != "ignorar" else "-"
        else:
            emu_cell = badge(j["emulador"])
            bios_cell = html.escape(j["bios_neogeo"] or "-")
            _fam, perfil, mapa, controle = resolver_botoes(j, cfg)
            botoes_cell = (f"<small>{html.escape(perfil or '-')}<br>"
                           + html.escape(resumo_mapa(mapa, controle)) + "</small>"
                           if j["emulador"] != "ignorar" else "-")
        linhas.append(
            "<tr>"
            f"<td><b>{html.escape(j['titulo'])}</b><br><small>{html.escape(j['arquivo'])} · {html.escape(j['hardware'])}</small></td>"
            f"<td>{emu_cell}</td><td>{bios_cell}</td><td>{botoes_cell}</td>"
            f"<td><small>{html.escape(j['motivo'])}</small></td>"
            + (f'<td><button type="submit" formaction="/jogar" formmethod="post" name="rom" value="{html.escape(j["arquivo"])}" '
               'style="font-size:16px;padding:10px 22px;background:#1f9d55;color:#fff;border:0;border-radius:8px;font-weight:bold">▶ Jogar</button></td>'
               if interativo and j["emulador"] != "ignorar" else "<td>-</td>")
            + "</tr>")
    atribuidos = jogadores_atribuidos(cfg)
    linhas_jogadores = []
    for c in listar_controles():
        jogador = next((j for j, a in atribuidos.items() if a["chave"] == c["chave"]), None)
        linhas_jogadores.append(
            f"<tr><td>{html.escape(c['nome'])}</td><td><small>{html.escape(c['porta'])}"
            + (f" · série {html.escape(c['serial'])}" if c["serial"] else " · sem número de série")
            + f"</small></td><td>{'Jogador ' + str(jogador) if jogador else '—'}</td></tr>")
    secao_jogadores = (
        '<h2>Jogadores 1 e 2 (placas encoder)</h2>'
        '<p><small>Placas Zero Delay idênticas podem trocar o jogador 1 com o 2. '
        'Clique em detectar e aperte qualquer botão do lado certo: o ArcaHit aprende a porta '
        'física de cada jogador e fixa a ordem no RetroArch, no MAME e no cardápio.</small></p>'
        + ('<table><tr><th>Controle</th><th>Porta física</th><th>Atribuição</th></tr>'
           + "".join(linhas_jogadores) + '</table>' if linhas_jogadores
           else '<p><small>Nenhum controle detectado nesta máquina agora.</small></p>')
        + '<form method="post" action="/jogadores-detectar"><p>'
          '<button name="jogador" value="1" type="submit" style="font-size:15px;padding:8px 18px">Detectar jogador 1 (aperte um botão dele)</button> '
          '<button name="jogador" value="2" type="submit" style="font-size:15px;padding:8px 18px">Detectar jogador 2</button></p></form>'
          '<form method="post" action="/jogadores-inverter"><p>'
          '<button type="submit" style="font-size:15px;padding:8px 18px">Inverter jogador 1 e 2</button> '
          '<small>Depois de detectar os dois, clique em Aplicar no cardápio.</small></p></form>')
    andamento = cfg.get("calibracao_andamento") or {}
    passo = int(andamento.get("passo", 0))
    if cfg.get("calibracao"):
        estado_calibracao = "Calibração salva do operador ativa."
    elif passo:
        estado_calibracao = f"Calibração em andamento: passo {passo + 1} de {len(PASSOS_CALIBRACAO)}."
    else:
        estado_calibracao = ("Mapeamento TM da fiação sequencial ativo (posição 1-6 nos terminais 1-6, "
                             "ficha no 9, start no 10). Calibre se a sua máquina for diferente.")
    if passo < len(PASSOS_CALIBRACAO):
        _nome_passo, rotulo_passo = PASSOS_CALIBRACAO[passo]
        botao_calibrar = (f'<form method="post" action="/calibrar-passo"><p>'
                          f'<button type="submit" style="font-size:15px;padding:8px 18px">Detectar aperto: {html.escape(rotulo_passo)}</button> '
                          f'<small>Aperte no jogador 1 depois de clicar (25 segundos).</small></p></form>')
    else:
        botao_calibrar = ""
    secao_calibracao = (
        '<h2>Calibração do painel de 6 botões</h2>'
        f'<p><small>{html.escape(estado_calibracao)}</small></p>'
        + botao_calibrar
        + '<form method="post" action="/calibrar-reiniciar"><p>'
          '<button type="submit" style="font-size:15px;padding:8px 18px">Recomeçar calibração</button> '
          '<small>Volta ao mapeamento TM da fiação sequencial.</small></p></form>')
    estado_wifi = wifi_status()
    redes = cfg.get("wifi_redes") or []
    opcoes_redes = "".join(f'<option value="{html.escape(r)}">{html.escape(r)}</option>' for r in redes)
    vol_atual = audio_volume()
    saidas_audio = audio_saidas()
    opcoes_saidas = "".join(f'<option value="{html.escape(i)}">{html.escape(d)}</option>' for i, d in saidas_audio)
    secao_sistema = (
        '<h2>Sistema (operador)</h2>'
        f'<p><small>Wi-Fi: <b>{html.escape(estado_wifi["conectado"] or "não conectado")}</b> · '
        f'IP: <b>{html.escape(estado_wifi["ip"] or "sem rede")}</b> · '
        'Gerenciador de arquivos: desbloqueie com o código TM no teclado e aperte <b>F1</b>.</small></p>'
        '<form method="post" action="/wifi-scan"><p>'
        '<button type="submit" style="font-size:15px;padding:8px 18px">Procurar redes Wi-Fi</button></p></form>'
        '<form method="post" action="/wifi-conectar"><p>'
        f'<select name="ssid" style="font-size:15px">{opcoes_redes}</select> '
        '<input type="password" name="senha" placeholder="senha da rede" style="font-size:15px"> '
        '<button type="submit" style="font-size:15px;padding:8px 18px">Conectar</button> '
        '<button type="submit" formaction="/wifi-desconectar" style="font-size:15px;padding:8px 18px">Desligar Wi-Fi</button></p></form>'
        '<form method="post" action="/volume"><p>'
        f'<label>Volume: <input type="range" name="valor" min="0" max="100" value="{vol_atual if vol_atual is not None else 50}" style="width:220px"> '
        f'<b>{vol_atual if vol_atual is not None else "?"}</b></label> '
        '<button type="submit" style="font-size:15px;padding:8px 18px">Aplicar volume</button> '
        '<button type="submit" formaction="/volume-mudo" style="font-size:15px;padding:8px 18px">Mudo</button></p></form>'
        '<form method="post" action="/audio-saida"><p>'
        f'<label>Saída de áudio: <select name="saida" style="font-size:15px">{opcoes_saidas}</select></label> '
        '<button type="submit" style="font-size:15px;padding:8px 18px">Trocar saída</button></p></form>'
        '<form method="post" action="/energia"><p>'
        '<button type="submit" name="acao" value="cardapio" style="font-size:15px;padding:8px 18px">Reiniciar cardápio</button> '
        '<button type="submit" name="acao" value="reiniciar" onclick="return confirm(&quot;Reiniciar a máquina?&quot;)" style="font-size:15px;padding:8px 18px">Reiniciar máquina</button> '
        '<button type="submit" name="acao" value="desligar" onclick="return confirm(&quot;Desligar a máquina?&quot;)" style="font-size:15px;padding:8px 18px">Desligar</button></p></form>'
        '<p><small>Remapear controles: use as seções Jogadores 1 e 2, Calibração do painel e os botões por jogo nesta página — ou o menu completo do sistema, desbloqueando o quiosque com o código TM.</small></p>')
    controle_atual = controle_da_maquina(cfg)
    controle_op = "".join(
        f'<option value="{c}"{" selected" if c == controle_atual else ""}>{html.escape(rot)}</option>'
        for c, rot in CONTROLES.items())
    seletor_controle = (
        f'<form method="post" action="/controle"><p><b>Controle da máquina:</b> '
        f'<select name="controle">{controle_op}</select> '
        f'<button type="submit" style="font-size:15px;padding:8px 18px">Trocar controle</button> '
        f'<small>Os perfis de botões abaixo seguem este controle. Painel arcade ou controle Xbox/PlayStation, com fio ou Bluetooth.</small></p></form>')
    secao_preparar = ""
    if interativo and os.name == "nt":
        st = status_emuladores(cfg)
        def marca(ok):
            return "✅" if ok else "❌"
        faltando = not (st["retroarch"] and st["fbneo"] and st["mame"])
        log_preparo = html.escape("\n".join(PREPARO["log"][-12:]))
        secao_preparar = (
            '<div style="border:2px solid #ffd23f;border-radius:10px;padding:14px;margin:14px 0">'
            '<b style="font-size:18px">Primeira vez? Deixe tudo pronto com um clique</b>'
            f'<p>RetroArch {marca(st["retroarch"])} &nbsp; FBNeo {marca(st["fbneo"])} &nbsp; '
            f'MAME {marca(st["mame"])} &nbsp; ROMs na pasta: {st["roms"]}</p>'
            + ('<form method="post" action="/preparar"><p>'
               '<button type="submit" style="font-size:17px;padding:12px 26px;background:#ffd23f;color:#111;border:0;border-radius:8px;font-weight:bold">Instalar emuladores</button> '
               '<small>Baixa o RetroArch, o FBNeo e o MAME das fontes oficiais (~300 MB) e deixa tudo na pasta do ArcaHit. Depois é só colocar os .zip das ROMs na pasta roms e escanear.</small></p></form>'
               if faltando and not PREPARO["rodando"] else '')
            + ('<p><b>Instalando...</b> acompanhe abaixo; a página atualiza sozinha.</p>'
               if PREPARO["rodando"] else '')
            + (f'<pre style="white-space:pre-wrap;background:#141a29;padding:10px;border-radius:8px">{log_preparo}</pre>'
               if PREPARO["log"] else '')
            + ('<script>setInterval(async()=>{const r=await fetch("/preparar-status");const d=await r.json();'
               'if(!d.rodando){location.reload();}},3000);</script>'
               if PREPARO["rodando"] else '')
            + '</div>')
    form_abre = '<form method="post" action="/salvar">' if interativo else ""
    form_fecha = '<p><button type="submit" style="font-size:16px;padding:10px 22px">Salvar configuração</button></p></form>' if interativo else ""
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TM ArcaHit — Catálogo</title>
<style>
body{{background:#0b0e14;color:#e6e6e6;font-family:system-ui,Arial,sans-serif;margin:20px}}
h1{{color:#ffd23f}} table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #26304a;padding:8px;text-align:left;vertical-align:top}}
th{{color:#8ab4ff}} select{{background:#141a29;color:#fff;border:1px solid #3a4a6b;padding:6px;border-radius:6px}}
small{{color:#9aa7bd}}
</style></head><body>
<h1>TM ArcaHit</h1>
<p>Catálogo de jogos e emulador escolhido para cada um. FBNeo e MAME abrigados no mesmo programa.</p>
{secao_preparar}
{seletor_controle if interativo else ''}
{secao_jogadores if interativo else ''}
{secao_calibracao if interativo else ''}
{secao_sistema if interativo else ''}
{'<form method="post" action="/upload" enctype="multipart/form-data"><p><input type="file" name="roms" multiple accept=".zip,.7z" style="font-size:15px"> <button type="submit" style="font-size:15px;padding:8px 18px">Enviar jogos</button> <small>Escolha os .zip/.7z (pode ser vários, incluindo o neogeo.zip) e envie: o ArcaHit guarda na máquina, escaneia e já aplica no cardápio.</small></p></form><form method="post" action="/scan"><p><button type="submit" style="font-size:15px;padding:8px 18px">Escanear pasta de ROMs</button> <small>Para ROMs copiadas pela rede (pasta share/roms) ou por pendrive: escaneia e atualiza a lista.</small></p></form><form method="post" action="/aplicar"><p><button type="submit" style="font-size:15px;padding:8px 18px">Aplicar no cardápio (TM OS)</button> <small>Instala a lista TM ARCADE, os emuladores por jogo e as BIOS, e reinicia o cardápio.</small></p></form>' if interativo else ''}
{form_abre}
<table><tr><th>Jogo</th><th>Emulador</th><th>BIOS Neo Geo</th><th>Botões (painel de 6)</th><th>Motivo da recomendação</th><th>Jogar</th></tr>
{''.join(linhas)}
</table>
{form_fecha}
</body></html>"""


def cmd_export(args):
    cfg = carregar_config()
    catalogo = carregar_catalogo()
    if not catalogo:
        print("Catálogo vazio. Rode o scan antes.")
        return 1
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    # HTML
    (EXPORT_DIR / "catalogo.html").write_text(gerar_html(catalogo), encoding="utf-8")
    # .opt do RetroArch (BIOS Neo Geo por jogo)
    opts = [str(escrever_opt_neogeo(j, cfg)) for j in catalogo if j["bios_neogeo"]]
    # Comandos de lançamento
    comandos = []
    for j in catalogo:
        cmd = comando_launch(j, cfg)
        if cmd:
            comandos.append(f"# {j['titulo']} ({j['arquivo']}) — {j['emulador']}\n{shlex.join(cmd)}")
    (EXPORT_DIR / "comandos.txt").write_text("\n\n".join(comandos) + "\n", encoding="utf-8")
    # gamelist.xml no formato do EmulationStation/Batocera (emulador/core por jogo).
    # Validar na máquina: versões do ES aceitam <emulator>/<core> por jogo.
    itens = []
    for j in catalogo:
        if j["emulador"] == "ignorar":
            continue
        emu, core = ("libretro", "fbneo") if j["emulador"] == "fbneo" else ("libretro", "mame")
        itens.append(
            f'  <game>\n    <path>./{html.escape(j["arquivo"])}</path>\n'
            f'    <name>{html.escape(j["titulo"])}</name>\n'
            f'    <emulator>{emu}</emulator>\n    <core>{core}</core>\n  </game>')
    gamelist = '<?xml version="1.0" encoding="UTF-8"?>\n<gameList>\n' + "\n".join(itens) + "\n</gameList>\n"
    (EXPORT_DIR / "gamelist-batocera.xml").write_text(gamelist, encoding="utf-8")
    print(f"Exportado para {EXPORT_DIR}:")
    print("  catalogo.html          — catálogo visual")
    print(f"  retroarch/config/FBNeo/*.opt — {len(opts)} arquivo(s) de BIOS Neo Geo por jogo")
    print("  comandos.txt           — comandos de lançamento de todos os jogos")
    print("  gamelist-batocera.xml  — emulador/core por jogo p/ EmulationStation (validar na máquina)")
    return 0


def sistema_batocera(jogo):
    """(sistema, emulador, core) no Batocera para o jogo, ou None."""
    if jogo["emulador"] == "fbneo":
        return ("neogeo", "libretro", "fbneo") if jogo["bios_neogeo"] else ("fbneo", "libretro", "fbneo")
    if jogo["emulador"] == "mame":
        return ("mame", "libretro", "mame")
    return None


def gerar_batocera(catalogo, cfg, base):
    """Gera a árvore de integração com o Batocera/TM OS em `base`.

    Retorna (por_sistema, opts, caminhos_colecao). A coleção TM ARCADE
    lista todos os jogos num cardápio único; os sistemas mame/fbneo/neogeo
    continuam existindo por baixo (é neles que o emulador de cada jogo roda).
    """
    por_sistema = {}
    for j in catalogo:
        s = sistema_batocera(j)
        if s:
            por_sistema.setdefault(s[0], []).append((j, s))
    for sistema, itens in sorted(por_sistema.items()):
        linhas = []
        for j, (_sis, emu, core) in itens:
            capa = DATA_DIR / "capas" / f"{j['shortname']}.png"
            img = ""
            if capa.exists() and capa.stat().st_size > 0:
                img_dir = base / "roms" / sistema / "images"
                img_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(capa, img_dir / capa.name)
                img = f'    <image>./images/{capa.name}</image>\n'
            linhas.append(
                f'  <game>\n    <path>./{html.escape(j["arquivo"])}</path>\n'
                f'    <name>{html.escape(j["titulo"])}</name>\n'
                f'{img}'
                f'    <emulator>{emu}</emulator>\n    <core>{core}</core>\n  </game>')
        destino = base / "roms" / sistema
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "gamelist.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<gameList>\n' + "\n".join(linhas) + "\n</gameList>\n",
            encoding="utf-8")
    opts_dir = base / "system" / "configs" / "retroarch" / "config" / "FBNeo"
    opts = [j for j in catalogo if j["bios_neogeo"]]
    for j in opts:
        escrever_opt_neogeo(j, cfg, opts_dir)
    # Botões por jogo: .rmp do RetroArch (FBNeo e MAME libretro) e, para o
    # MAME standalone, ctrlr + ini por jogo. Geramos os dois caminhos do
    # MAME para o perfil valer qualquer que seja o emulador escolhido.
    botoes_arquivos = []
    remaps_dir = base / "system" / "configs" / "retroarch" / "config" / "remaps"
    mame_dir = base / "system" / "configs" / "mame"
    for j in catalogo:
        if j["emulador"] == "fbneo":
            destino = remaps_dir / "FinalBurn Neo" / f"{j['shortname']}.rmp"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(gerar_rmp(j, cfg, "fbneo"), encoding="utf-8")
            botoes_arquivos.append(destino.relative_to(base))
        elif j["emulador"] == "mame":
            for core_nome in ("MAME", "MAME 2003-Plus"):
                destino = remaps_dir / core_nome / f"{j['shortname']}.rmp"
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(gerar_rmp(j, cfg, "mame"), encoding="utf-8")
                botoes_arquivos.append(destino.relative_to(base))
            destino = mame_dir / "ctrlr" / f"tm-{j['shortname']}.cfg"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(gerar_ctrlr_mame(j, cfg), encoding="utf-8")
            botoes_arquivos.append(destino.relative_to(base))
            destino = mame_dir / "ini" / f"{j['shortname']}.ini"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(gerar_ini_mame(j), encoding="utf-8")
            botoes_arquivos.append(destino.relative_to(base))
    # Coleção única do cardápio: um caminho absoluto por jogo.
    caminhos = []
    for sistema, itens in sorted(por_sistema.items()):
        for j, _s in itens:
            caminhos.append(f"/userdata/roms/{sistema}/{j['arquivo']}")
    caminhos.sort(key=lambda c: c.lower())
    colecao_dir = base / "system" / "configs" / "emulationstation" / "collections"
    colecao_dir.mkdir(parents=True, exist_ok=True)
    (colecao_dir / f"custom-{COLECAO_TM}.cfg").write_text(
        "\n".join(caminhos) + ("\n" if caminhos else ""), encoding="utf-8")
    return por_sistema, opts, caminhos, botoes_arquivos


def cmd_export_batocera(args):
    cfg = carregar_config()
    catalogo = carregar_catalogo()
    if not catalogo:
        print("Catálogo vazio. Rode o scan antes.")
        return 1
    base = EXPORT_DIR / "batocera"
    por_sistema, opts, caminhos, botoes_arquivos = gerar_batocera(catalogo, cfg, base)
    (base / "LEIA-ME.txt").write_text(
        "Integração TM ArcaHit -> Batocera / TM OS\n"
        "================================================\n\n"
        "Jeito fácil (na própria máquina TM OS): rode `arcahit aplicar-batocera`\n"
        "ou clique em \"Aplicar no cardápio\" na página do ArcaHit. Ele instala\n"
        "tudo abaixo, com backup do que já existia.\n\n"
        "Jeito manual:\n"
        "1. Copie roms/<sistema>/gamelist.xml para /userdata/roms/<sistema>/gamelist.xml\n"
        "   (sistemas: mame, fbneo, neogeo) e garanta a ROM de cada jogo na pasta\n"
        "   do sistema indicado.\n"
        "2. Copie system/configs/retroarch/config/FBNeo/*.opt para\n"
        "   /userdata/system/configs/retroarch/config/FBNeo/ (BIOS Neo Geo por jogo).\n"
        "3. Copie system/configs/retroarch/config/remaps/ para\n"
        "   /userdata/system/configs/retroarch/config/remaps/ (botões por jogo\n"
        "   no RetroArch) e system/configs/mame/ para\n"
        "   /userdata/system/configs/mame/ (botões por jogo no MAME standalone).\n"
        "4. Copie system/configs/emulationstation/collections/custom-TM ARCADE.cfg\n"
        "   para /userdata/system/configs/emulationstation/collections/ — é a lista\n"
        "   única que o jogador vê; os sistemas ficam escondidos (es_settings TM).\n"
        "5. Reinicie o EmulationStation e confira um jogo de cada emulador,\n"
        "   incluindo os botões (Neo Geo: A B C em cima, D embaixo no perfil TM).\n\n"
        "Observação: as tags <emulator>/<core> por jogo são o mecanismo de\n"
        "override do EmulationStation do Batocera; valide na sua versão antes\n"
        "de usar em máquina de cliente.\n",
        encoding="utf-8")
    print(f"Exportado para {base}:")
    for sistema, itens in sorted(por_sistema.items()):
        print(f"  roms/{sistema}/gamelist.xml — {len(itens)} jogo(s)")
    print(f"  system/configs/retroarch/config/FBNeo/*.opt — {len(opts)} arquivo(s) de BIOS Neo Geo")
    print(f"  botões por jogo — {len(botoes_arquivos)} arquivo(s) de remapeamento (.rmp/ctrlr/ini)")
    print(f"  coleção {COLECAO_TM} — {len(caminhos)} jogo(s) no cardápio único")
    print("  LEIA-ME.txt — como instalar no Batocera")
    return 0


def _instalar_arquivo(origem, destino):
    """Copia origem->destino com backup datado se o destino já existir e diferir."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    novo = origem.read_bytes()
    if destino.exists() and destino.read_bytes() == novo:
        return "igual"
    if destino.exists():
        from datetime import datetime
        backup = destino.with_name(destino.name + ".bak-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(destino, backup)
        destino.write_bytes(novo)
        return f"atualizado (backup: {backup.name})"
    destino.write_bytes(novo)
    return "instalado"


def _garantir_rom(jogo, sistema, copiar=False):
    """Garante a ROM em /userdata/roms/<sistema>/ (link simbólico ou cópia)."""
    destino = USERDATA / "roms" / sistema / jogo["arquivo"]
    if destino.exists():
        return "já estava"
    origem = Path(jogo["caminho"])
    if not origem.exists():
        return "ROM não encontrada no caminho do scan"
    destino.parent.mkdir(parents=True, exist_ok=True)
    if copiar:
        shutil.copy2(origem, destino)
        return "copiada"
    try:
        destino.symlink_to(origem)
        return "link criado"
    except OSError:
        shutil.copy2(origem, destino)
        return "copiada (link não foi possível)"


def _mesclar_es_settings(extras=None):
    """Aplica as chaves TM no es_settings.cfg preservando o restante.

    extras: {nome: valor} de chaves string adicionais (ex.: jogadores).
    """
    import xml.etree.ElementTree as ET
    caminho = USERDATA / "system" / "configs" / "emulationstation" / "es_settings.cfg"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if caminho.exists():
        try:
            arvore = ET.parse(caminho)
            raiz = arvore.getroot()
        except ET.ParseError:
            raiz = ET.Element("config")
            arvore = ET.ElementTree(raiz)
    else:
        raiz = ET.Element("config")
        arvore = ET.ElementTree(raiz)
    existentes = {}
    for filho in list(raiz):
        existentes[(filho.tag, filho.get("name"))] = filho
    for nome, (tipo, valor) in ES_SETTINGS_TM.items():
        filho = existentes.get((tipo, nome))
        if filho is None:
            filho = ET.SubElement(raiz, tipo)
            filho.set("name", nome)
        filho.set("value", valor)
    for nome, valor in (extras or {}).items():
        filho = existentes.get(("string", nome))
        if filho is None:
            filho = ET.SubElement(raiz, "string")
            filho.set("name", nome)
        filho.set("value", valor)
    try:
        ET.indent(arvore, space="\t")
    except Exception:
        pass
    arvore.write(caminho, encoding="utf-8", xml_declaration=True)
    return caminho


def _mesclar_batocera_conf(ajustes):
    """Mescla chaves no batocera.conf preservando o restante (com backup)."""
    caminho = USERDATA / "system" / "batocera.conf"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    linhas = caminho.read_text(encoding="utf-8", errors="ignore").splitlines() if caminho.exists() else []
    restantes = dict(ajustes)
    novas = []
    for linha in linhas:
        chave = linha.split("=", 1)[0].strip() if "=" in linha else None
        if chave in restantes:
            novas.append(f"{chave}={restantes.pop(chave)}")
        else:
            novas.append(linha)
    for chave, valor in restantes.items():
        novas.append(f"{chave}={valor}")
    texto = "\n".join(novas) + "\n"
    if caminho.exists() and caminho.read_text(encoding="utf-8", errors="ignore") != texto:
        from datetime import datetime
        backup = caminho.with_name(caminho.name + ".bak-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(caminho, backup)
    caminho.write_text(texto, encoding="utf-8")
    return caminho


def batocera_conf_botoes(cfg):
    """Ajustes de botões no batocera.conf conforme o controle da máquina.

    O FBNeo enxerga o painel de 6 botões (dispositivo libretro 261) ou o
    controle moderno Xbox/PlayStation (517), e o RetroArch lê os
    remapeamentos por jogo da pasta de remaps do ArcaHit.
    """
    device = "261" if controle_da_maquina(cfg) == "painel6" else "517"
    return {
        **{f"{sistema}.retroarch.input_libretro_device_p{p}": device
           for sistema in ("fbneo", "neogeo") for p in (1, 2, 3, 4)},
        **{f"{sistema}.retroarch.input_remapping_directory": "/userdata/system/configs/retroarch/config/remaps"
           for sistema in ("fbneo", "neogeo", "mame")},
    }


def cmd_aplicar_batocera(args):
    """Instala gamelists, coleção TM, BIOS por jogo e ajustes do cardápio no TM OS."""
    cfg = carregar_config()
    catalogo = carregar_catalogo()
    if not catalogo:
        print("Catálogo vazio. Rode o scan antes.")
        return 1
    if not USERDATA.is_dir():
        print(f"{USERDATA} não existe — aplicar-batocera é para rodar no Batocera/TM OS.")
        return 1
    base = EXPORT_DIR / "batocera"
    por_sistema, opts, caminhos, botoes_arquivos = gerar_batocera(catalogo, cfg, base)
    copiar = getattr(args, "copiar", False)
    print("Aplicando no cardápio TM OS:")
    for sistema, itens in sorted(por_sistema.items()):
        for j, _s in itens:
            estado = _garantir_rom(j, sistema, copiar=copiar)
            if estado != "já estava":
                print(f"  {j['arquivo']} -> roms/{sistema}/ ({estado})")
        r = _instalar_arquivo(base / "roms" / sistema / "gamelist.xml",
                               USERDATA / "roms" / sistema / "gamelist.xml")
        print(f"  roms/{sistema}/gamelist.xml: {r} ({len(itens)} jogo(s))")
        img_base = base / "roms" / sistema / "images"
        if img_base.is_dir():
            n_img = 0
            for img in sorted(img_base.glob("*.png")):
                _instalar_arquivo(img, USERDATA / "roms" / sistema / "images" / img.name)
                n_img += 1
            if n_img:
                print(f"  roms/{sistema}/images: {n_img} capa(s)")
    for j in opts:
        r = _instalar_arquivo(
            base / "system" / "configs" / "retroarch" / "config" / "FBNeo" / f"{j['shortname']}.opt",
            USERDATA / "system" / "configs" / "retroarch" / "config" / "FBNeo" / f"{j['shortname']}.opt")
        print(f"  BIOS {j['arquivo']}: {r}")
    instalados = 0
    for rel in botoes_arquivos:
        r = _instalar_arquivo(base / rel, USERDATA / rel)
        if r != "igual":
            instalados += 1
    print(f"  botões por jogo: {len(botoes_arquivos)} arquivo(s) de remapeamento ({instalados} novo(s)/atualizado(s))")
    _mesclar_batocera_conf(batocera_conf_botoes(cfg))
    _mesclar_batocera_conf({
        "global.retroarch.video_font_enable": "0",
        "global.retroarch.notification_show_when_menu_is_alive": "0",
        "global.retroarch.notification_show_autoconfig": "0",
        "global.retroarch.notification_show_config_override_load": "0",
        "global.retroarch.notification_show_remap_load": "0",
        "global.retroarch.notification_show_sram_load": "0",
    })
    print(f"  batocera.conf: FBNeo em modo {CONTROLES[controle_da_maquina(cfg)]} e pasta de remaps do RetroArch")
    for linha in _aplicar_jogadores(cfg):
        print(f"  {linha} — fixo no RetroArch, no MAME e no cardápio")
    _aplicar_calibracao_padrao(cfg)
    if cfg.get("calibracao"):
        print("  painel: calibração salva do operador instalada")
    elif any(c["vid"] == "0079" and c["pid"] == "0006" for c in listar_controles()):
        print("  painel: mapeamento TM da fiação sequencial instalado (calibre na página se a ficha/start estiverem em outros terminais)")
    # BIOS Neo Geo: o Batocera espera neogeo.zip em /userdata/bios.
    bios_neogeo = next((j for j in catalogo if j["shortname"] == "neogeo"), None)
    if bios_neogeo:
        destino = USERDATA / "bios" / "neogeo.zip"
        if not destino.exists() and Path(bios_neogeo["caminho"]).exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            try:
                destino.symlink_to(Path(bios_neogeo["caminho"]))
            except OSError:
                shutil.copy2(bios_neogeo["caminho"], destino)
            print("  bios/neogeo.zip: instalado a partir das ROMs")
    r = _instalar_arquivo(
        base / "system" / "configs" / "emulationstation" / "collections" / f"custom-{COLECAO_TM}.cfg",
        USERDATA / "system" / "configs" / "emulationstation" / "collections" / f"custom-{COLECAO_TM}.cfg")
    print(f"  coleção {COLECAO_TM}: {r} ({len(caminhos)} jogo(s))")
    _mesclar_es_settings()
    print("  es_settings.cfg: cardápio TM aplicado (quiosque, lista única, sistemas escondidos)")
    if getattr(args, "reiniciar", False):
        swissknife = shutil.which("batocera-es-swissknife")
        if swissknife:
            subprocess.run([swissknife, "--restart"], check=False)
            print("  EmulationStation reiniciado.")
        else:
            print("  batocera-es-swissknife não encontrado; reinicie o EmulationStation manualmente.")
    print("Pronto. O jogador vê só a lista TM ARCADE; o emulador roda por baixo.")
    return 0


# --------------------------------------------------------------------------
# Página web local de configuração
# --------------------------------------------------------------------------

class ArcaHitHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/preparar-status":
            corpo = json.dumps(PREPARO).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        catalogo = carregar_catalogo()
        corpo = gerar_html(catalogo, interativo=True).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_POST(self):
        if self.path == "/jogar":
            tamanho = int(self.headers.get("Content-Length", 0))
            corpo = self.rfile.read(tamanho).decode("utf-8", "replace")
            rom = parse_qs(corpo).get("rom", [""])[0]
            cfg = carregar_config()
            jogo = achar_jogo(carregar_catalogo(), rom)
            if jogo:
                ajuste = cfg.get("jogos", {}).get(jogo["shortname"], {})
                if ajuste.get("emulador"):
                    jogo = dict(jogo, emulador=ajuste["emulador"])
                if ajuste.get("bios"):
                    jogo = dict(jogo, bios_neogeo=ajuste["bios"])
                cmd = comando_launch(jogo, cfg)
                if cmd:
                    escrever_opt_neogeo(jogo, cfg, cfg["caminhos"].get("retroarch_config_dir") or None)
                    escrever_botoes_launch(jogo, cfg)
                    binario = shutil.which(cmd[0]) or (cmd[0] if Path(cmd[0]).exists() else None)
                    if binario:
                        subprocess.Popen(cmd)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/preparar":
            import threading
            if not PREPARO["rodando"]:
                threading.Thread(target=_preparar_em_thread, daemon=True).start()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/upload":
            salvos = _salvar_uploads(self)
            if salvos:
                class Args:
                    pasta = str(pasta_roms())
                cmd_scan(Args())
                if USERDATA.is_dir():
                    class ArgsAplicar:
                        reiniciar = True
                    cmd_aplicar_batocera(ArgsAplicar())
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        tamanho = int(self.headers.get("Content-Length", 0))
        corpo = self.rfile.read(tamanho).decode("utf-8", "replace")
        if self.path == "/jogadores-detectar":
            dados_j = parse_qs(corpo)
            jogador = dados_j.get("jogador", ["1"])[0]
            cfg_atual = carregar_config()
            outro = "2" if jogador == "1" else "1"
            excluir = {cfg_atual.get("jogadores", {}).get(outro)} - {None}
            achado = detectar_aperto(25, excluir=excluir)
            if achado and jogador in ("1", "2"):
                cfg = carregar_config()
                cfg.setdefault("jogadores", {})[jogador] = achado["chave"]
                salvar_config(cfg)
                _aplicar_jogadores(cfg)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/jogadores-inverter":
            cfg = carregar_config()
            aprendidos = cfg.get("jogadores", {}) or {}
            if aprendidos.get("1") and aprendidos.get("2"):
                aprendidos["1"], aprendidos["2"] = aprendidos["2"], aprendidos["1"]
                cfg["jogadores"] = aprendidos
                salvar_config(cfg)
                _aplicar_jogadores(cfg)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/calibrar-passo":
            cfg = carregar_config()
            andamento = cfg.get("calibracao_andamento") or {"passo": 0, "mapa": {}}
            passo = int(andamento.get("passo", 0))
            if passo < len(PASSOS_CALIBRACAO):
                nome, _rotulo = PASSOS_CALIBRACAO[passo]
                achado = detectar_evento(25, nome_passo=nome)
                if achado:
                    controle, entrada = achado
                    andamento.setdefault("mapa", {})[nome] = list(entrada)
                    andamento["controle"] = controle["chave"]
                    andamento["passo"] = passo + 1
                    if andamento["passo"] >= len(PASSOS_CALIBRACAO):
                        cfg["calibracao"] = {"controle": controle["chave"], "mapa": andamento["mapa"]}
                        cfg.pop("calibracao_andamento", None)
                        salvar_config(cfg)
                        if USERDATA.is_dir():
                            _escrever_es_input(controle, _entradas_da_calibracao(
                                {k: tuple(v) for k, v in andamento["mapa"].items()}))
                    else:
                        cfg["calibracao_andamento"] = andamento
                        salvar_config(cfg)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/calibrar-reiniciar":
            cfg = carregar_config()
            cfg.pop("calibracao", None)
            cfg.pop("calibracao_andamento", None)
            salvar_config(cfg)
            _aplicar_calibracao_padrao(cfg)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/wifi-scan":
            cfg = carregar_config()
            cfg["wifi_redes"] = wifi_redes() or []
            salvar_config(cfg)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/wifi-conectar":
            dados_w = parse_qs(corpo)
            ssid = dados_w.get("ssid", [""])[0]
            senha = dados_w.get("senha", [""])[0]
            if ssid:
                wifi_conectar(ssid, senha)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/wifi-desconectar":
            wifi_desconectar()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/volume":
            dados_v = parse_qs(corpo)
            try:
                audio_definir_volume(int(dados_v.get("valor", ["50"])[0]))
            except ValueError:
                pass
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/volume-mudo":
            audio_mudo()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/audio-saida":
            dados_a = parse_qs(corpo)
            saida = dados_a.get("saida", [""])[0]
            if saida:
                audio_definir_saida(saida)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/energia":
            dados_e = parse_qs(corpo)
            acao = dados_e.get("acao", [""])[0]
            if acao == "cardapio":
                _rodar(["batocera-es-swissknife", "--restart"], timeout=15)
            elif acao == "reiniciar":
                _rodar(["reboot"], timeout=10)
            elif acao == "desligar":
                _rodar(["poweroff"], timeout=10)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/controle":
            dados_controle = parse_qs(corpo)
            tipo = dados_controle.get("controle", [None])[0]
            if tipo in CONTROLES:
                cfg = carregar_config()
                cfg["globais"]["controle"] = tipo
                salvar_config(cfg)
                catalogo = carregar_catalogo()
                for j in catalogo:
                    _fam, perfil, _mapa, _c = resolver_botoes(j, cfg)
                    j["perfil_botoes"] = perfil
                salvar_catalogo(catalogo)
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/scan":
            class Args:
                pasta = ""
            cmd_scan(Args())
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/aplicar":
            class Args:
                copiar = False
                reiniciar = True
            rc = cmd_aplicar_batocera(Args())
            msg = ("Cardápio TM aplicado. No TM OS ele reinicia sozinho; se não reiniciar, reinicie o EmulationStation." if rc == 0
                   else "Não foi possível aplicar (rode o scan antes; aplicar é para o TM OS).")
            corpo_resp = (f"<!DOCTYPE html><html lang=\"pt-BR\"><meta charset=\"utf-8\">"
                          f"<body style=\"background:#0b0e14;color:#e6e6e6;font-family:system-ui,Arial,sans-serif;margin:20px\">"
                          f"<h1>TM ArcaHit</h1><p>{html.escape(msg)}</p>"
                          f"<p><a style=\"color:#ffd23f\" href=\"/\">Voltar ao catálogo</a></p></body></html>").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo_resp)))
            self.end_headers()
            self.wfile.write(corpo_resp)
            return
        dados = parse_qs(corpo)
        cfg = carregar_config()
        catalogo = carregar_catalogo()
        for j in catalogo:
            emu = dados.get(f"emu_{j['shortname']}", [None])[0]
            bios = dados.get(f"bios_{j['shortname']}", [None])[0]
            if emu in ("fbneo", "mame", "ignorar"):
                cfg["jogos"].setdefault(j["shortname"], {})["emulador"] = emu
                j["emulador"] = emu
            if bios in BIOS_NEOGEO and j["bios_neogeo"]:
                cfg["jogos"].setdefault(j["shortname"], {})["bios"] = bios
                j["bios_neogeo"] = bios
            # Botões: família, perfil pronto, mapa personalizado ou perfil novo.
            fam_sel = dados.get(f"fam_{j['shortname']}", [None])[0]
            perfil_sel = dados.get(f"perfil_{j['shortname']}", [None])[0]
            novo_perfil = (dados.get(f"novoperfil_{j['shortname']}", [""])[0] or "").strip()
            if fam_sel in FAMILIAS_BOTOES:
                botoes_cfg = cfg["jogos"].setdefault(j["shortname"], {}).setdefault("botoes", {})
                botoes_cfg["familia"] = fam_sel
                j["familia_botoes"] = fam_sel
                mapa_editado = {}
                for botao in FAMILIAS_BOTOES[fam_sel]["botoes"]:
                    valor = dados.get(f"btn_{j['shortname']}_{botao}", [""])[0]
                    if valor in RETROPAD_ID:
                        mapa_editado[botao] = valor
                if novo_perfil:
                    cfg.setdefault("perfis_botoes", {}).setdefault(fam_sel, {})[novo_perfil] = {
                        "dispositivo": dispositivo(controle_da_maquina(cfg)), "mapa": mapa_editado}
                    botoes_cfg["perfil"] = novo_perfil
                    botoes_cfg.pop("mapa", None)
                elif perfil_sel == "personalizado":
                    botoes_cfg["mapa"] = mapa_editado
                    botoes_cfg.pop("perfil", None)
                elif perfil_sel in perfis_disponiveis(cfg, fam_sel):
                    botoes_cfg["perfil"] = perfil_sel
                    botoes_cfg.pop("mapa", None)
                _fam, perfil_efetivo, _mapa, _controle = resolver_botoes(j, cfg)
                j["perfil_botoes"] = perfil_efetivo
        salvar_config(cfg)
        salvar_catalogo(catalogo)
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()


def cmd_web(args):
    host = getattr(args, "host", "127.0.0.1")
    servidor = ThreadingHTTPServer((host, args.porta), ArcaHitHandler)
    print(f"TM ArcaHit em http://{host}:{args.porta}  (Ctrl+C para parar)")
    if host == "0.0.0.0":
        print("Visível na rede local (celular/PC da mesma rede). Use só em rede confiável: a página não tem senha.")
    else:
        print("Só nesta máquina (localhost). Configure o emulador e a BIOS de cada jogo e clique em Salvar.")
    if getattr(args, "abrir", False):
        import threading
        import webbrowser
        threading.Timer(0.8, webbrowser.open, args=(f"http://127.0.0.1:{args.porta}",)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")
    return 0


def cmd_init(args):
    salvar_config(carregar_config())
    print(f"Configuração em {CONFIG_PATH}")
    print("Edite os caminhos (retroarch, cores, mame) se a sua máquina for diferente do padrão Batocera.")
    return 0


# --------------------------------------------------------------------------

def cmd_preparar(args):
    try:
        ok = preparar_emuladores()
    except Exception as e:  # noqa: BLE001
        print(f"ERRO ao preparar: {e}")
        return 1
    return 0 if ok else 1


def cmd_status(args):
    st = status_emuladores()
    print("Estado do ArcaHit:")
    print(f"  RetroArch: {st['retroarch'] or 'NÃO INSTALADO'}")
    print(f"  Core FBNeo: {st['fbneo'] or 'NÃO INSTALADO'}")
    print(f"  MAME: {st['mame'] or 'NÃO INSTALADO'}")
    print(f"  ROMs na pasta ({st['pasta_roms']}): {st['roms']}")
    if not (st["retroarch"] and st["fbneo"] and st["mame"]):
        print("  -> Rode 'ArcaHit.exe preparar' ou clique em 'Instalar emuladores' na página.")
    return 0


def cmd_catalogo_json(args):
    class ArgsScan:
        pasta = None
    cmd_scan_quieto = _scan_silencioso()
    print(json.dumps(cmd_scan_quieto, ensure_ascii=False))
    return 0


def _scan_silencioso():
    cfg = carregar_config()
    pasta = pasta_roms()
    if not pasta.is_dir():
        return []
    indice = carregar_gamelist()
    arquivos = sorted([p for p in pasta.rglob("*") if p.suffix.lower() in (".zip", ".7z")])
    catalogo = [montar_entrada(p, indice, cfg) for p in arquivos]
    salvar_catalogo(catalogo)
    return catalogo


def cmd_status_json(args):
    st = status_emuladores()
    print(json.dumps({
        "retroarch": bool(st["retroarch"]),
        "fbneo": bool(st["fbneo"]),
        "mame": bool(st["mame"]),
        "roms": st["roms"],
        "pasta_roms": st["pasta_roms"],
    }, ensure_ascii=False))
    return 0


SISTEMAS_CAPAS = {
    "neogeo": "SNK - Neo Geo",
}


def _urls_capa(jogo):
    """URLs candidatas da capa no repositório público de thumbnails do libretro."""
    import re
    import urllib.parse
    titulo = jogo["titulo"]
    variantes = [titulo]
    # O repositório de capas usa os títulos do MAME, que diferem dos do FBNeo:
    # "(NGM-2570 ~ NGH-2570)" vira "(NGM-2570) (NGH-2570)" ou "(NGM-2570)(NGH-2570)",
    # "(bootleg of X)" vira "(bootleg) [Bootleg]" e alguns subtítulos são minúsculos.
    tilde_junto = re.sub(r"\(([^)]*?) ~ ([^)]*?)\)", r"(\1)(\2)", titulo)
    tilde_espaco = re.sub(r"\(([^)]*?) ~ ([^)]*?)\)", r"(\1) (\2)", titulo)
    for v in (tilde_junto, tilde_espaco):
        if v != titulo:
            variantes.append(v)
            m = re.match(r"^(.* - )([^(]+?)(\s*\(.*)$", v)
            if m:
                variantes.append(m.group(1) + m.group(2).lower() + m.group(3))
    bootleg = re.sub(r"\(bootleg of [^)]*\)", "(bootleg) [Bootleg]", titulo)
    if bootleg != titulo:
        variantes.append(bootleg)
    sem_parenteses = re.sub(r"\s*\([^)]*\)\s*$", "", titulo).strip()
    sem_parenteses = re.sub(r"\s*\([^)]*\)\s*$", "", sem_parenteses).strip()
    if sem_parenteses and sem_parenteses != titulo:
        variantes.append(sem_parenteses)
    if " / " in titulo:
        variantes.append(titulo.split(" / ")[0].strip())
        # No repositório, o título duplo usa " _ " e o segundo subtítulo minúsculo.
        junto = titulo.replace(" / ", " _ ")
        variantes.append(junto)
        m = re.match(r"^(.* - )(.* - )([^(]+?)(\s*\(.*)$", junto)
        if m:
            variantes.append(m.group(1) + m.group(2) + m.group(3).lower() + m.group(4))
    if " _ " in titulo:
        variantes.append(titulo.split(" _ ")[0].strip())
    sistema = "SNK_-_Neo_Geo" if eh_neogeo({"hardware": jogo.get("hardware", "")}) else "MAME"
    urls = []
    for nome in variantes:
        limpo = nome
        for ch in '&*/:`<>?\\|':
            limpo = limpo.replace(ch, "_")
        urls.append("https://raw.githubusercontent.com/libretro-thumbnails/" + sistema +
                    "/master/Named_Boxarts/" + urllib.parse.quote(limpo) + ".png")
    return urls


def baixar_capas(log=print):
    """Baixa capas dos jogos do catálogo para DATA_DIR/capas/<shortname>.png."""
    catalogo = carregar_catalogo()
    destino = DATA_DIR / "capas"
    destino.mkdir(parents=True, exist_ok=True)
    baixadas = 0
    for jogo in catalogo:
        if jogo["emulador"] == "ignorar":
            continue
        alvo = destino / f"{jogo['shortname']}.png"
        if alvo.exists() and alvo.stat().st_size > 0:
            continue
        ok = False
        for url in _urls_capa(jogo):
            try:
                _baixar(url, alvo, log)
                ok = True
                break
            except Exception:  # noqa: BLE001 - tenta a próxima variante
                alvo.unlink(missing_ok=True)
        if ok:
            baixadas += 1
        else:
            log(f"Sem capa para {jogo['shortname']} (repositório sem essa arte).")
    log(f"Capas: {baixadas} baixada(s) nova(s).")
    return baixadas


def cmd_capas(args):
    baixar_capas()
    return 0


def main():
    p = argparse.ArgumentParser(prog="arcahit", description="TM ArcaHit — MAME e FBNeo no mesmo programa")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("preparar", help="baixa e instala RetroArch, FBNeo e MAME ao lado do ArcaHit (Windows)")
    s.set_defaults(func=cmd_preparar)

    s = sub.add_parser("status", help="mostra o que está instalado: emuladores e ROMs")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("scan", help="varre a pasta de ROMs e monta o catálogo (padrão: pasta roms ao lado do programa)")
    s.add_argument("pasta", nargs="?", default="")
    s.set_defaults(func=cmd_scan)

    s = sub.add_parser("list", help="mostra o catálogo")
    s.add_argument("--detalhes", action="store_true")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("set", help="define o emulador de um jogo")
    s.add_argument("rom")
    s.add_argument("emulador", choices=["fbneo", "mame", "ignorar"])
    s.set_defaults(func=cmd_set)

    s = sub.add_parser("bios", help="define a BIOS Neo Geo (MVS/AES/UniBIOS)")
    s.add_argument("rom", nargs="?", default="")
    s.add_argument("bios", choices=BIOS_NEOGEO)
    s.add_argument("--global", dest="global_", action="store_true", help="aplica a todos os Neo Geo")
    s.set_defaults(func=cmd_bios)

    s = sub.add_parser("launch", help="lança o jogo no emulador configurado")
    s.add_argument("rom")
    s.add_argument("--dry-run", action="store_true", help="só mostra o comando, não executa")
    s.set_defaults(func=cmd_launch)

    s = sub.add_parser("botoes", help="mostra ou define o perfil de botões do jogo (painel de 6 botões)")
    s.add_argument("rom")
    s.add_argument("perfil", nargs="*", help="nome do perfil (sem nome, só mostra o atual)")
    s.add_argument("--familia", choices=list(FAMILIAS_BOTOES), help="troca a família de botões do jogo")
    s.set_defaults(func=cmd_botoes)

    s = sub.add_parser("controle", help="tipo de controle da máquina: painel6, gamepad-xbox ou gamepad-ps")
    s.add_argument("tipo", nargs="?", choices=list(CONTROLES), help="sem tipo, só mostra o atual")
    s.set_defaults(func=cmd_controle)

    s = sub.add_parser("jogadores", help="fixa jogador 1 e 2 (placas Zero Delay idênticas)")
    s.add_argument("--detectar", action="store_true", help="aprende os jogadores pelo aperto de botão")
    s.add_argument("--inverter", action="store_true", help="troca jogador 1 e 2")
    s.add_argument("--limpar", action="store_true", help="apaga a atribuição salva")
    s.set_defaults(func=cmd_jogadores)

    s = sub.add_parser("calibrar", help="calibração guiada do painel de 6 botões (aperte na ordem)")
    s.add_argument("--reiniciar", action="store_true", help="apaga a calibração salva")
    s.set_defaults(func=cmd_calibrar)

    s = sub.add_parser("wifi", help="Wi-Fi da máquina: status, listar, conectar, desconectar")
    s.add_argument("acao", nargs="?", default="status", choices=["status", "listar", "conectar", "desconectar"])
    s.add_argument("ssid", nargs="?")
    s.add_argument("senha", nargs="?")
    s.set_defaults(func=cmd_wifi)

    s = sub.add_parser("volume", help="volume do sistema: mostra ou define (0-100, mudo)")
    s.add_argument("valor", nargs="?")
    s.set_defaults(func=cmd_volume)

    s = sub.add_parser("sistema", help="resumo do sistema do operador (Wi-Fi, IP, volume)")
    s.set_defaults(func=cmd_sistema)

    s = sub.add_parser("pix-info", help="JSON com a tecla/ação de moeda para o serviço Pix")
    s.add_argument("rom")
    s.set_defaults(func=cmd_pix_info)

    s = sub.add_parser("export", help="exporta catálogo HTML, .opt do RetroArch, comandos e gamelist")
    s.set_defaults(func=cmd_export)

    s = sub.add_parser("export-batocera", help="exporta gamelist por sistema + .opt prontos para o Batocera/TM OS")
    s.set_defaults(func=cmd_export_batocera)

    s = sub.add_parser("aplicar-batocera", help="instala o cardápio TM no Batocera/TM OS (coleção única, quiosque, BIOS por jogo)")
    s.add_argument("--copiar", action="store_true", help="copia as ROMs para as pastas de sistema em vez de criar links")
    s.add_argument("--reiniciar", action="store_true", help="reinicia o EmulationStation ao final")
    s.set_defaults(func=cmd_aplicar_batocera)

    s = sub.add_parser("web", help="página local de configuração")
    s.add_argument("--porta", type=int, default=8765)
    s.add_argument("--host", default="127.0.0.1", help="127.0.0.1 = só esta máquina; 0.0.0.0 = rede local (TM OS)")
    s.add_argument("--abrir", action="store_true", help="abre o navegador automaticamente")
    s.set_defaults(func=cmd_web)

    s = sub.add_parser("init", help="cria o config.json padrão")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("catalogo-json", help="escaneia e imprime o catálogo em JSON (para a janela do ArcaHit)")
    s.set_defaults(func=cmd_catalogo_json)

    s = sub.add_parser("status-json", help="status dos emuladores em JSON (para a janela do ArcaHit)")
    s.set_defaults(func=cmd_status_json)

    s = sub.add_parser("capas", help="baixa as capas dos jogos (repositório público libretro) para o cardápio")
    s.set_defaults(func=cmd_capas)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
