# Encoders TM — o problema do jogador 1/2 e as alternativas às Zero Delay

Guia da TM GAMES para as placas que ligam o painel (manetes e botões) ao
PC. Escrito em 20/12/2026, com preços conferidos na data.

## Por que o jogador 1 e o 2 trocam de lugar

A placa Zero Delay genérica (chip DragonRise) é um encoder USB de 1
jogador. Numa máquina de 2 jogadores vão **duas placas idênticas**: mesmo
código USB (0079:0006), mesmo nome ("Generic USB Joystick") e **nenhum
número de série**. Para o sistema, as duas são gêmeas — quem é o jogador
1 depende da ordem em que o USB enumera as placas, e essa ordem pode
mudar ao trocar de porta, ligar num hub ou simplesmente reiniciar. É um
problema conhecido e documentado na wiki do Batocera ("Dragonrise
encoders: player 1 and player 2's inputs are swapped").

## O que o TM OS já faz para corrigir (sem trocar de placa)

1. **Correção no kernel (de fábrica na imagem):** o parâmetro
   `usbhid.quirks=0x0079:0x0006:0x040` entra na linha de boot do PC e dos
   Raspberry Pi. Ele faz o kernel tratar cada placa como um controle
   separado e estável — é a correção documentada para esse encoder.
2. **Detecção por aperto de botão (uma vez por máquina):** na página do
   ArcaHit, seção **Jogadores 1 e 2**, clique em "Detectar jogador 1" e
   aperte qualquer botão do lado esquerdo; depois o mesmo no jogador 2.
   O ArcaHit aprende qual **porta física** do PC é de cada jogador e fixa
   a ordem no RetroArch, no MAME e no cardápio. Se um dia inverter, o
   botão **Inverter jogador 1 e 2** resolve sem abrir a máquina.
3. **Regra prática de montagem:** ligue sempre a placa do jogador 1 na
   mesma porta USB (cole uma etiqueta "P1" na porta e no cabo). A
   detecção amarra o jogador à porta; manter a porta mantém a ordem.

Com isso, o estoque atual de Zero Delay continua utilizável. As
alternativas abaixo são para as próximas máquinas — todas eliminam a
causa do problema (placas gêmeas sem identidade), cada uma de um jeito.

## Alternativas comparadas

| Placa | Jogadores | Preço conferido | Como resolve o P1/P2 | Pontos fortes | Pontos fracos |
|---|---|---|---|---|---|
| **Zero Delay genérica** (atual) | 1 por placa (2 placas) | US$ 4–10 cada (AliExpress) | Não resolve sozinha; o TM OS corrige (acima) | Barata, fiação pronta com terminais | Gêmeas sem série; qualidade variável; modo analógico/digital confunde |
| **Xin-Mo XM-10** | 2 numa placa só | US$ 26.99 (DIY Retro Arcade) | Uma placa só apresenta os 2 jogadores em ordem fixa de fábrica | Barata; um USB só; 30 entradas; plug and play | Há relatos de input lag perceptível; qualidade genérica |
| **GP2040-CE em Raspberry Pi Pico** | 1 por Pico (2 Picos) | Pico R$ 49,90–71,68 no Brasil (Mercado Livre) ou ~R$ 12–24 importado; placa pronta com terminais US$ 27–37 | Cada Pico tem número de série único do chip — o sistema nunca confunde as duas | Latência abaixo de 1 ms (a menor de todas); modos Xbox, PlayStation, Switch e teclado; configuração pelo navegador; firmware aberto e gratuito; a TM grava em casa | Exige soldar/terminar os fios no Pico (sem harness pronto no Pico puro); PS4 nativo pede dongle de autenticação (no TM OS, modo Xbox resolve) |
| **Ultimarc I-PAC2** | 2 numa placa só | US$ 41.95 (Arcade Renovations) / € 39,99 | Uma placa só, ordem fixa; em modo teclado nem existe "ordem de controle" | A mais confiável do mercado arcade; 32 entradas (2 manetes, 8 botões por jogador, ficha e start dedicados); modos teclado, Xbox e gamepad; suporte no Batocera desde a v34 | A mais cara; importação; configuração pelo programa WinIPAC |
| **Brook Zero-Pi Fighting Board** | 1 por placa | ~US$ 25–30 | Identidade própria por placa | Qualidade premium de fightstick; modos PS4/Xbox | Preço por jogador alto para máquina de 2P; foco em fightstick, não em painel |

## Decisão dos sócios (20/12/2026)

Mateus decidiu **manter as placas Zero Delay com a correção do TM OS**
(quirk no boot + detecção de jogadores + calibração do painel). As
alternativas abaixo ficam registradas para revisão futura — se um dia a
troca de jogadores voltar a incomodar ou uma máquina premium pedir, a
recomendação continua sendo o GP2040-CE em Pico.

## Recomendação para a TM GAMES

- **Padronizar o GP2040-CE em Raspberry Pi Pico** nas máquinas novas:
  é a alternativa mais barata que elimina o problema pela raiz (série
  única por placa), tem a menor latência — argumento de venda em jogo de
  luta — e combina com o perfil maker da TM: gravar o firmware é arrastar
  um arquivo para a placa, e a configuração (inclusive qual botão é
  qual) é feita pelo navegador. Custo por máquina de 2 jogadores: dois
  Picos (≈ R$ 100–145 no Brasil) mais terminais de parafuso.
- **I-PAC2 para máquina premium ou cliente que não quer manutenção:**
  uma placa só, ordem impossível de trocar, ficha/start dedicados e
  reputação de décadas no arcade. Custa mais e vem de fora.
- **Xin-Mo XM-10 como meio-termo rápido:** uma placa só resolve a
  troca, mas a latência relatada a deixa atrás das duas acima.
- **Zero Delay do estoque:** manter com a correção do TM OS (quirk +
  detecção). Não comprar mais para máquina nova de 2 jogadores.

## Como cada alternativa conversa com o TM OS

- **GP2040-CE em modo Xbox:** o TM OS enxerga como controle Xbox — na
  página do ArcaHit, "Controle da máquina" em **Controle Xbox**, e os
  perfis de botões por jogo funcionam como nos controles. A detecção de
  jogadores amarra cada Pico pelo número de série.
- **I-PAC2 em modo Xbox (dual XInput):** idem, controle Xbox; a ordem
  P1/P2 vem fixa da placa. Em modo teclado, os botões viram teclas (o
  padrão MAME: ficha 5/6, start 1/2) — funciona, mas os perfis de
  botões do ArcaHit são feitos para controle; prefira o modo Xbox.
- **Xin-Mo XM-10:** aparece como dois controles genéricos; a detecção de
  jogadores do ArcaHit fixa a ordem (uma placa só, ordem estável).

## Teste de bancada sugerido (antes de padronizar)

1. Montar um painel de teste com 2 Picos GP2040-CE (modo Xbox) e rodar
   a matriz de jogos (MK2, KOF '98, Metal Slug, Sunset Riders 4P).
2. Conferir: ordem P1/P2 após 10 reinícios e troca de portas USB;
   latência percebida em jogo de luta; ficha/start nos dois lados.
3. Repetir com o I-PAC2 se os sócios quiserem comparar o custo-benefício
   na prática.
