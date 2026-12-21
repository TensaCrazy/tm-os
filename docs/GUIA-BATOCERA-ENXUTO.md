# Guia: Batocera enxuto da TM GAMES (só MAME + FinalBurn Neo)

Este guia monta uma imagem do Batocera para placas de PC (x86_64) contendo
apenas **MAME** e **FinalBurn Neo (FBNeo)**, sem os outros emuladores, sem
Kodi e sem Steam. A configuração já está pronta no arquivo
`batocera-x86_64-tmgames.board`, entregue junto com este guia.

> A compilação **não** foi executada nesta máquina (RAM limitada e o build
> completo leva horas). O entregável é o código-fonte localizado, a
> configuração pronta e este passo a passo para compilar numa máquina
> adequada.

## 1. O que foi preparado

| Arquivo | O que é |
|---|---|
| `src/` | Código-fonte oficial do Batocera (clone raso de `github.com/batocera-linux/batocera.linux`) |
| `batocera-x86_64-tmgames.board` | Configuração de board enxuta (novo alvo `x86_64-tmgames`) |
| `batocera-enxuto.patch` | Diff comentado em relação ao board oficial x86_64 |
| `REMOVIDOS-E-MANTIDOS.md` | Lista do que sai, do que fica e por quê |
| `GUIA-BATOCERA-ENXUTO.md` | Este guia |

## 2. Requisitos da máquina de compilação

- **Sistema:** Linux (Ubuntu é o mais usado pelos desenvolvedores do projeto). Docker no Windows não é estável o bastante para esse build.
- **Docker** instalado e funcionando (o método oficial compila dentro de um contêiner).
- **RAM:** pelo menos 8 GB; 12 GB ou mais se for compilar o MAME (ele é o pacote mais pesado que mantivemos).
- **Disco:** a árvore de compilação x86_64 passa de 100 GB durante o build (downloads + objetos). Reserve 150 GB livres para folga.
- **CPU:** quanto mais núcleos, melhor. A primeira compilação leva horas; as seguintes reaproveitam o cache (ccache já vem ligado).
- **Ferramentas no host:** `git` e `make` (o resto fica dentro do contêiner).

## 3. Preparar o código-fonte

Se for compilar em outra máquina, clone de novo lá (o clone daqui serve de
referência):

```bash
git clone https://github.com/batocera-linux/batocera.linux.git
cd batocera.linux
git submodule init
git submodule update
```

O submodule `buildroot` é obrigatório para compilar.

## 4. Aplicar a configuração enxuta

Copie o arquivo de board para a pasta de configurações:

```bash
cp batocera-x86_64-tmgames.board configs/
```

Nenhum arquivo existente do projeto é alterado. O Makefile descobre os
alvos a partir de `configs/batocera-*.board`, então o novo alvo é
`x86_64-tmgames`.

O que esse board faz, em resumo:

1. Parte do board oficial x86_64 (mesmo kernel, boot e drivers).
2. **Não liga o Kodi** (`BR2_PACKAGE_BATOCERA_KODI22` fica desligado).
3. **Desliga o `BR2_PACKAGE_BATOCERA_ALL_SYSTEMS`** que o
   `batocera-board.common` liga — é ele que seleciona todos os emuladores
   de console, portátil, computador, Wine, ports, Flash e o Steam.
4. Liga manualmente só: RetroArch, FBNeo, MAME (núcleo libretro atual,
   2003-Plus e standalone).

Para conferir a configuração gerada antes de compilar (rápido, não compila
nada):

```bash
make x86_64-tmgames-defconfig
grep -E "ALL_SYSTEMS|KODI22|STEAM|FBNEO|LIBRETRO_MAME|PACKAGE_MAME" configs/batocera-x86_64-tmgames_defconfig
```

Esperado: `ALL_SYSTEMS`, `KODI22` e `STEAM` como "is not set" (ou ausentes),
e FBNeo/MAME como `=y`. Se algum símbolo aparecer diferente, o Kconfig
ajustou por dependência — anote e revise antes do build completo.

## 5. Compilar

```bash
make build-docker-image   # só na primeira vez: monta o contêiner de build
make x86_64-tmgames-build
```

Para usar todos os núcleos:

```bash
PARALLEL_BUILD=1 make x86_64-tmgames-build
```

A imagem sai em:

```
output/x86_64-tmgames/images/
```

O arquivo é um `.img.gz` com a versão, a plataforma e a data no nome.
**Atenção:** cada novo build substitui a pasta de imagens; se quiser
guardar uma versão, copie o arquivo para fora antes de compilar de novo.

## 6. Gravar no pendrive ou SSD

1. Descompacte o `.img.gz` se o gravador pedir (o balenaEtcher aceita o
   `.gz` direto).
2. Grave com **balenaEtcher** (Windows/Linux/Mac) ou **Rufus** (Windows,
   modo DD/imagem de disco).
3. Use um pendrive ou SSD dedicado ao teste — a gravação apaga o destino.

## 7. Testar numa máquina da TM GAMES antes de trocar as demais

1. **Escolha uma máquina de teste** e faça backup das ROMs, saves e do
   `batocera.conf` atuais dela (a partição de dados é separada, mas backup
   nunca é demais).
2. Boote pelo pendrive/SSD novo (menu de boot da placa, geralmente F8/F11/F12
   ou Del para ajustar a ordem).
3. Confira o básico:
   - A máquina sobe direto para o EmulationStation, sem Kodi no menu.
   - Só aparecem os sistemas de arcade (MAME/FBNeo) — sistemas sem ROMs
     não são listados.
   - Copie um conjunto pequeno de ROMs de teste (um jogo CPS, um Neo Geo,
     um clássico que só roda no MAME) e abra cada um.
   - Teste os dois jogadores: alavancas, botões, coin e start.
   - Teste som, resolução da tela e o desligamento pelo menu.
4. Se algo falhar, anote o jogo e o comportamento. Logs úteis ficam em
   `/userdata/system/logs/` (ex.: `es_launch_stderr.log`).
5. Só depois de uma semana de uso real na máquina de teste, replique a
   imagem nas demais — e guarde a imagem oficial antiga como retorno.

### Ajustes finos possíveis depois do primeiro teste

- **Placa fraca engasgando no MAME atual:** use o núcleo MAME 2003-Plus
  para os jogos clássicos (já incluído).
- **Quer Naomi/Atomiswave:** troque as linhas manuais do board por
  `BR2_PACKAGE_BATOCERA_ARCADE_SYSTEMS=y` (traz Flycast e os outros
  emuladores de arcade junto).
- **Imagem ainda grande:** remova `BR2_PACKAGE_MAME=y` (standalone) e
  fique só com os núcleos libretro, ou desligue
  `BR2_PACKAGE_BATOCERA_TOOLS`/`EXTRAS`.

## 8. Plano B: enxugar sem compilar (imagem oficial)

Se compilar não for viável agora, dá para deixar a imagem oficial com
cara de "só fliperama" sem gerar imagem nova. Isso **não** reduz o
tamanho nem o tempo de boot, mas esconde tudo que não é arcade:

1. **Mostre só o sistema arcade:** crie um `es_systems.cfg` personalizado
   em `/userdata/system/configs/emulationstation/` contendo apenas as
   entradas de arcade (MAME/FBNeo). O EmulationStation passa a listar só
   esses sistemas.
2. **Apague as pastas de ROMs** dos outros sistemas em `/userdata/roms/`
   (ou deixe-as vazias — sistema sem jogo não aparece, mas o
   `es_systems.cfg` personalizado garante o resultado).
3. **Desligue Kodi e Steam do menu:** nas configurações do
   EmulationStation (menu principal → configurações de interface/sistema),
   desative a exibição do Kodi; o Steam só aparece se instalado/ativado —
   não o ative.
4. **Trave a interface:** ative o modo quiosque/kid do EmulationStation
   para o jogador não entrar nas configurações.

O plano B resolve a experiência do jogador hoje; a imagem compilada
resolve tamanho, boot e manutenção no longo prazo.

## 9. Licença e boas práticas

- O Batocera é software livre (LGPLv3). Usar e modificar para as máquinas
  da TM GAMES é permitido; se um dia distribuírem a imagem modificada,
  mantenham os avisos de licença e disponibilizem o código-fonte
  modificado, como a licença pede.
- Não incluam ROMs ou BIOS na imagem distribuída; cada máquina recebe os
  jogos separadamente, como já fazem hoje.
- Melhorias gerais que descobrirem no caminho podem ser enviadas de volta
  ao projeto como pull request — o `AGENTS.md` do repositório explica as
  regras da casa.
