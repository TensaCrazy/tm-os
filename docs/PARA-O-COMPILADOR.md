# TM OS — instruções para compilar (para o programador)

Obrigado por compilar o TM OS, o sistema Linux da TM GAMES para os
fliperamas. É um fork enxuto do Batocera (só arcade: MAME + FBNeo) com o
TM ArcaHit integrado. O kit já foi auditado: as configurações dos
quatro alvos foram validadas no Kconfig e o script confere tudo de novo
antes de compilar. Seu trabalho é rodar o script, acompanhar e devolver
as imagens.

## O que você precisa

- Uma máquina **Linux** (Ubuntu 24.04 recomendado) ou uma VM Linux forte,
  com acesso **root**.
- **12 GB de RAM** no mínimo (32 GB é o ideal; o MAME é o pacote pesado).
- **150 GB livres** para compilar só o PC, ou **250 GB** para os quatro
  alvos de uma vez.
- Internet (o build baixa o Batocera, o Buildroot e os pacotes).
- Tempo: a primeira compilação leva **horas** (estimativa de 2 a 5 h no
  alvo de PC numa máquina de 8 núcleos; os alvos de Pi somam mais tempo).
  Builds seguintes reaproveitam o cache e são bem mais rápidas.

Sem máquina Linux? O arquivo `GUIA-COMPILAR-NA-NUVEM.md` mostra como
fazer numa VM por hora da Hetzner por menos de R$ 10.

## Passo a passo

```bash
tar xzf tm-os-fontes.tar.gz
cd tm-os-fontes
tmux new -s tmos          # opcional, mas recomendado: sobrevive a desconexões
bash compilar-tm-os.sh x86_64
```

O script faz tudo sozinho:

1. Confere RAM, disco e root (para na hora se algo faltar);
2. Instala Docker, git e make;
3. Clona o Batocera **travado no commit validado** (`fbbdd380`) e o
   submodule Buildroot;
4. Aplica os boards TM e o overlay TM (ArcaHit, intro de boot com a logo,
   cardápio TM ARCADE, quiosque);
5. **Confere a configuração dos alvos antes de compilar** — se qualquer
   símbolo sair do esperado, ele para com o erro em vez de queimar horas;
6. Monta o contêiner de build e compila, gravando tudo em
   `build-tm-os.log`;
7. No fim, lista as imagens geradas e o `sha256sum` de cada uma.

Se o build cair no meio (queda de rede, desligamento), rode o mesmo
comando de novo: ele retoma de onde parou.

## Alvos

| Comando | Imagem gerada |
|---|---|
| `bash compilar-tm-os.sh x86_64` | PC, NUC e mini PC (Intel/AMD/Nvidia) — **comece por este** |
| `bash compilar-tm-os.sh bcm2711` | Raspberry Pi 4 |
| `bash compilar-tm-os.sh bcm2712` | Raspberry Pi 5 |
| `bash compilar-tm-os.sh bcm2837` | Raspberry Pi 3 |
| `bash compilar-tm-os.sh` (sem argumento) | Só o PC (x86_64), igual ao primeiro comando |
| `bash compilar-tm-os.sh todos` | Os quatro alvos em sequência |

Recomendação: compile primeiro o `x86_64`, devolva a imagem para o
Mateus testar numa máquina real, e só depois gere as de Pi.

## O que devolver para o Mateus

- Os arquivos `.img.gz` de `output/<alvo>-tmgames/images/`;
- O `sha256sum` de cada imagem (o script imprime no fim; está no log);
- O arquivo `build-tm-os.log` inteiro, mesmo se der tudo certo;
- Se algo falhar: o log + a mensagem de erro exata. Não tente corrigir
  mudando o board ou o script por conta própria — manda o log que a
  correção sai daqui, para o kit continuar reproduzível.

## Conferência rápida depois de compilar (opcional, 10 min)

Grave a imagem de PC num pendrive (balenaEtcher ou Rufus em modo DD),
boote numa máquina e confira:

- [ ] A intro TM GAMES aparece (logo se montando, ARCADE MACHINE,
      INSERT COIN) e cai direto no cardápio;
- [ ] O cardápio abre na lista **TM ARCADE**, sem telas de sistema;
- [ ] O quiosque está travado (menu de configurações não abre); o código
      de desbloqueio é direita, baixo, baixo, direita, baixo, direita;
- [ ] Com ROMs em `/userdata/roms`, um jogo Neo Geo abre no FBNeo e um
      Mortal Kombat abre no MAME, sem telas de aviso antes;
- [ ] **Calibre o painel de 6 botões antes de testar os jogos** (folha
      `CALIBRACAO-PAINEL-6-BOTOES.md` no kit): desbloqueie o quiosque,
      configure o controle apertando Y=posição 1, X=2, L=3, B=4, A=5, R=6.
      Sem isso, os perfis por jogo parecem trocados mesmo estando certos;
- [ ] Os botões respeitam o perfil de cada jogo no painel de 6 botões:
      no Neo Geo, A B C na fileira de cima e D embaixo à esquerda; no
      Mortal Kombat, HP Block HK em cima e LP LK embaixo;
- [ ] Um controle Xbox ou PlayStation funciona: ligue no USB (ou pareie
      por Bluetooth no menu do sistema, desbloqueando o quiosque com o
      código direita, baixo, baixo, direita, baixo, direita), configure
      o controle uma vez no menu de controles, troque o "Controle da
      máquina" na página do ArcaHit para Xbox ou PlayStation, aplique e
      confira o Neo Geo no controle (A esquerda, B baixo, C cima,
      D direita) e a ficha no botão de menu;
- [ ] Com duas placas Zero Delay ligadas, o jogador 1 e o 2 não trocam:
      na página do ArcaHit, seção Jogadores 1 e 2, detecte os dois lados
      (aperte um botão de cada), aplique, abra um jogo de luta e confira
      que o manete da esquerda é o jogador 1; reinicie a máquina e
      confira de novo;
- [ ] O painel já nasce calibrado para a fiação sequencial: rode o teste
      de 5 minutos da folha CALIBRACAO-PAINEL-6-BOTOES.md (KOF '98 com D
      embaixo, SFA3, MK2, ficha/start). Se a ficha ou o start estiverem
      em outros terminais, use a calibração guiada na página do ArcaHit e
      repita o teste;
- [ ] Enviar um jogo novo pela página (botão Enviar jogos) faz o jogo
      aparecer na lista TM ARCADE sem reiniciar a máquina;
- [ ] Na seção Sistema da página: procurar redes Wi-Fi, conectar numa
      rede com senha e ver o IP; mexer no volume e ouvir a diferença;
- [ ] Com teclado: desbloquear com o código TM (Esc, Enter, Enter, Esc,
      Enter, Esc) e apertar F1 — o gerenciador de arquivos abre em
      /userdata (no Pi 3 não há F1, limitação conhecida);
- [ ] A página do ArcaHit responde em `http://IP-DA-MAQUINA:8765` na rede
      local.

Qualquer item que falhar: anote o jogo/comportamento e mande junto com o
log. Obrigado!
