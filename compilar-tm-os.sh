#!/bin/bash
# TM OS — compilação completa numa VM Linux (nuvem ou PC local)
# Uso: rode como root, numa pasta com o tm-os-fontes.tar.gz extraído:
#   tar xzf tm-os-fontes.tar.gz && cd tm-os-fontes && bash compilar-tm-os.sh
# Alvos: x86_64 (padrão, PC/mini PC), bcm2711 (Pi 4), bcm2712 (Pi 5),
# bcm2837 (Pi 3) ou "todos". Ex.: bash compilar-tm-os.sh bcm2712
# Requisitos: Ubuntu 24.04 (ou Debian recente), 12 GB+ de RAM, 150 GB+ livres.
# Se cair no meio, rode o script de novo: ele reaproveita o que já compilou.
set -euo pipefail

ALVO="${1:-x86_64}"
case "$ALVO" in
  x86_64|bcm2711|bcm2712|bcm2837) ALVOS=("$ALVO") ;;
  todos) ALVOS=(x86_64 bcm2711 bcm2712 bcm2837) ;;
  *) echo "ERRO: alvo inválido '$ALVO' (use x86_64, bcm2711, bcm2712, bcm2837 ou todos)"; exit 1 ;;
esac

# Versão do Batocera travada: é a árvore contra a qual o board TM foi
# validado (Kconfig conferido em 20/12/2026). Não troque sem revalidar.
BATOCERA_COMMIT="fbbdd380f50278d7298513c4073de059e32e6882"

cd "$(dirname "$0")"
LOG="build-tm-os.log"
exec > >(tee -a "$LOG") 2>&1
echo "== TM OS: build iniciado em $(date '+%Y-%m-%d %H:%M:%S') (log: $LOG) =="

echo "== TM OS: verificando a máquina =="
RAM_GB=$(free -g | awk '/^Mem:/{print $2}')
DISCO_GB=$(df -BG --output=avail . | tail -1 | tr -dc '0-9')
echo "RAM: ${RAM_GB} GB | Disco livre: ${DISCO_GB} GB | CPUs: $(nproc)"
[ "$RAM_GB" -ge 11 ] || { echo "ERRO: precisa de pelo menos 12 GB de RAM (o MAME é pesado)."; exit 1; }
[ "$DISCO_GB" -ge 140 ] || { echo "ERRO: precisa de pelo menos 150 GB livres."; exit 1; }
[ "$(id -u)" = "0" ] || { echo "ERRO: rode como root (na VM da Hetzner o login já é root)."; exit 1; }

echo "== TM OS: instalando Docker, git e make =="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq docker.io git make curl ca-certificates >/dev/null
systemctl enable --now docker >/dev/null 2>&1 || service docker start
docker --version
docker info >/dev/null 2>&1 || { echo "ERRO: Docker instalado mas não respondeu (docker info falhou)."; exit 1; }

echo "== TM OS: baixando o Batocera na versão travada ($BATOCERA_COMMIT) =="
if [ ! -d batocera.linux/.git ]; then
  mkdir -p batocera.linux
  git -C batocera.linux init -q
  git -C batocera.linux remote add origin https://github.com/batocera-linux/batocera.linux.git 2>/dev/null || true
fi
git -C batocera.linux fetch --depth 1 origin "$BATOCERA_COMMIT"
git -C batocera.linux checkout -q "$BATOCERA_COMMIT"
cd batocera.linux
git submodule update --init --depth 1 buildroot
echo "Batocera em: $(git log -1 --format='%H %ci %s')"

echo "== TM OS: aplicando boards e overlay TM =="
cp ../batocera-*-tmgames.board configs/
mkdir -p board/batocera/tmgames
cp -r ../overlay-tmgames/* board/batocera/tmgames/

echo "== TM OS: correção das placas Zero Delay/DragonRise (jogadores trocados) =="
# Duas placas Zero Delay idênticas (0079:0006) sem número de série fazem o
# jogador 1 e o 2 trocarem de lugar. O quirk HID_QUIRK_MULTI_INPUT faz o
# kernel tratar cada placa como um controle separado e estável (correção
# documentada na wiki do Batocera para encoders DragonRise).
QUIRK="usbhid.quirks=0x0079:0x0006:0x040"
if ! grep -q "$QUIRK" board/batocera/x86/boot/syslinux.cfg; then
  sed -i "s|^\(\s*APPEND .*\)$|\1 $QUIRK|" board/batocera/x86/boot/syslinux.cfg
fi
for cmdline in board/batocera/broadcom/bcm2711/boot/cmdline.txt \
               board/batocera/broadcom/bcm2712/boot/cmdline.txt \
               board/batocera/broadcom/bcm2837/boot/cmdline.txt; do
  if [ -f "$cmdline" ] && ! grep -q "$QUIRK" "$cmdline"; then
    sed -i "s|$| $QUIRK|" "$cmdline"
  fi
done
grep -q "$QUIRK" board/batocera/x86/boot/syslinux.cfg || { echo "ERRO: quirk Zero Delay não entrou no syslinux.cfg"; exit 1; }
echo "Quirk aplicado no boot do PC e dos Raspberry Pi."

conferir_config() {
  local alvo="$1"
  local config="output/${alvo}-tmgames/.config"
  [ -f "$config" ] || { echo "ERRO: defconfig de $alvo não gerou $config"; return 1; }
  local falhou=0
  for simbolo in BR2_PACKAGE_LIBRETRO_FBNEO=y BR2_PACKAGE_PYTHON3=y; do
    grep -q "^$simbolo" "$config" || { echo "ERRO ($alvo): $simbolo ausente na configuração final"; falhou=1; }
  done
  if ! grep -qE "^BR2_PACKAGE_(LIBRETRO_MAME|LIBRETRO_MAME2003_PLUS|MAME)=y" "$config"; then
    echo "ERRO ($alvo): nenhum MAME (atual, 2003-Plus ou standalone) na configuração final"; falhou=1
  fi
  for simbolo in BR2_PACKAGE_BATOCERA_ALL_SYSTEMS=y BR2_PACKAGE_BATOCERA_KODI22=y BR2_PACKAGE_BATOCERA_STEAM=y; do
    grep -q "^$simbolo" "$config" && { echo "ERRO ($alvo): $simbolo ligado, mas o TM OS é só arcade"; falhou=1; }
  done
  grep -q "board/batocera/tmgames/fsoverlay" "$config" || { echo "ERRO ($alvo): overlay TM fora da configuração final"; falhou=1; }
  [ "$falhou" = "0" ] || return 1
  echo "Configuração de $alvo aprovada: só FBNeo + MAME + Python, overlay TM presente."
}

echo "== TM OS: conferindo as configurações (rápido, sem compilar) =="
for alvo in "${ALVOS[@]}"; do
  make "${alvo}-tmgames-defconfig" >/dev/null
  conferir_config "$alvo" || { echo "Configuração reprovada — não vou gastar horas compilando assim."; exit 1; }
done

echo "== TM OS: montando o contêiner de build (só na primeira vez) =="
make build-docker-image

for alvo in "${ALVOS[@]}"; do
  echo "== TM OS: compilando $alvo (horas na primeira vez; pode desconectar e voltar) =="
  echo "Para acompanhar de outra sessão: tail -f $LOG"
  PARALLEL_BUILD=1 make "${alvo}-tmgames-build"
  echo "== TM OS: $alvo pronto =="
  ls -lh "output/${alvo}-tmgames/images/"
  sha256sum "output/${alvo}-tmgames/images/"*.img.gz
done
echo "Baixe o(s) .img.gz para o seu PC, grave com balenaEtcher/Rufus e teste numa máquina."
echo "Depois de baixar, você já pode apagar a VM para parar de pagar."
