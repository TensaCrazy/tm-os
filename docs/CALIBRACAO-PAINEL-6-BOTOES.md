# TM GAMES — Calibração do painel de 6 botões + teste de botões por jogo

Folha de bancada para o primeiro boot do TM OS (e para o teste do ArcaHit no
Windows). Ela fecha a ponta que os perfis de botões por jogo assumem: **antes**
de testar qualquer jogo, o painel físico precisa estar calibrado uma única vez.
Calibrou certo uma vez, todos os perfis (Neo Geo, Mortal Kombat, Street
Fighter, genéricos) valem para todos os jogos. Sem calibrar, cada jogo parece
errado de um jeito diferente e o diagnóstico vira caça ao fantasma.

## O painel TM (referência única)

```
   1     2     3      ← fileira de cima
   4     5     6      ← fileira de baixo
```

Cada posição tem um nome no RetroPad (convenção do painel de 6 botões do
FBNeo, conferida em `retro_input.cpp`):

| Posição no painel | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Nome RetroPad | Y | X | L | B | A | R |

É essa tabela que os perfis do ArcaHit usam. A calibração abaixo faz o
hardware obedecer a ela, seja qual for a fiação da máquina.

## Passo 1 — Calibrar no TM OS (uma vez por máquina/encoder)

**Fiação TM (sequencial): a calibração já vem pronta.** As máquinas TM usam
placas Zero Delay com fiação sequencial (terminal 1 na posição 1, 2 na 2...),
e o TM OS instala de fábrica o mapeamento TM dessa fiação (posições 1–6 nos
terminais 1–6, ficha no terminal 9, start no 10). Nesse caso, pule direto
para o teste de 5 minutos (passo 2). Se o teste mostrar ficha/start trocados
ou botões fora do lugar, use a **calibração guiada do ArcaHit**: na página de
configuração, seção **Calibração do painel de 6 botões**, clique em detectar
e aperte cada posição na ordem pedida (1 a 6, ficha, start e as quatro
direções). Ela grava o mapeamento real da máquina e dispensa o menu do
sistema. O caminho pelo menu, abaixo, continua válido como alternativa.

1. Ligue a máquina e desbloqueie o quiosque com o código TM no controle do
   jogador 1: **direita, baixo, baixo, direita, baixo, direita**
   (teclado: Esc, Enter, Enter, Esc, Enter, Esc).
2. Abra **Configurações de controles → Configurar um controle** e segure um
   botão do painel do jogador 1 quando o sistema pedir.
3. Na tela de mapeamento, aperte o botão físico **pela tabela**, não pela
   ordem dos botões. Quando a tela pedir cada nome, aperte a posição indicada:

   | A tela pede | Aperte no painel |
   |---|---|
   | Y | posição **1** (cima, esquerda) |
   | X | posição **2** (cima, meio) |
   | L (pageup) | posição **3** (cima, direita) |
   | B | posição **4** (baixo, esquerda) |
   | A | posição **5** (baixo, meio) |
   | R (pagedown) | posição **6** (baixo, direita) |
   | Select | botão de **ficha** do jogador 1 |
   | Start | botão **Start** do jogador 1 |
   | Hotkey | o mesmo botão de **ficha** (Select) |
   | Direções | manche do jogador 1 |
   | L2, R2, L3, R3, analógicos | **pular** (segurar um botão já mapeado) |

4. Repita para o jogador 2 (e 3/4 nas máquinas de 4 jogadores), com a mesma
   tabela no painel dele.
5. Trave o quiosque de novo. A calibração fica salva na máquina e **não**
   precisa ser refeita a cada jogo.

Notas que evitam confusão no menu: no cardápio, **confirmar é a posição 5**
(A) e **voltar é a posição 4** (B). Sair do jogo continua sendo
ficha+Start (hotkey+Start).

### Se a máquina usa encoder Xinmotek (XM-02 e similares)

O Batocera já reconhece o Xinmotek por um preset próprio, mas o preset dele
assume outra ordem (botão USB 1=Y, 2=B, 3=A, 4=X, 5=L, 6=R). Dois caminhos,
os dois corretos:

- **Calibrar pela tabela acima** (recomendado): o mapeamento manual substitui
  o preset e a fiação pode ficar como está.
- **Fiar pelos nomes**: posição 1→terminal 1 (Y), 2→terminal 4 (X),
  3→terminal 5 (L), 4→terminal 2 (B), 5→terminal 3 (A), 6→terminal 6 (R).
  Assim o preset já nasce certo, sem calibração manual.

Sintoma clássico de Xinmotek fiado em ordem sequencial (1→1, 2→2, 3→3…) sem
calibração: no Street Fighter, a posição 2 dá chute fraco em vez de soco
médio, a 3 dá chute médio, a 4 dá soco médio e a 5 dá soco forte — os meios
trocados em pares. Se vir esse padrão, é calibração, não perfil do jogo.

## Passo 2 — Teste de botões por jogo (5 minutos, nesta ordem)

Rode com os perfis padrão do ArcaHit já aplicados ("Aplicar no cardápio" na
página de configuração, ou o boot já aplica sozinho):

| # | Jogo | O que apertar | Esperado |
|---|---|---|---|
| 1 | KOF '98 (Neo Geo, perfil MVS TM) | posições 1, 2, 3, 4 | A (soco fraco) na 1, B (chute fraco) na 2, C (soco forte) na 3, D (chute forte) na **4, embaixo à esquerda**. Posições 5 e 6 não fazem ação do jogo |
| 2 | Metal Slug (Neo Geo) | posições 1, 2, 3 | tiro na 1, pulo na 2, granada na 3 |
| 3 | Street Fighter Alpha 3 | as 6 posições | socos fracos/médios/fortes em cima (1, 2, 3), chutes embaixo (4, 5, 6) |
| 4 | Mortal Kombat II (MAME) | as 6 posições | HP na 1, Block na 2, HK na 3, LP na 4, LK na 5; posição 6 sem ação (Run só existe no MK3/UMK3) |
| 5 | Sunset Riders | posições 1 e 2 | tiro e pulo nas duas de cima |
| 6 | Qualquer jogo de 2P | ficha e Start do P2 | P2 entra com a ficha dele, sem mexer no P1; botões do P2 seguem a mesma tabela |
| 7 | Sair do jogo | ficha+Start | volta ao cardápio TM ARCADE |

Aprovou os 7: os botões estão fechados para a máquina inteira. Anote o
resultado na matriz de bancada junto com emulador/BIOS de cada jogo.

## Diagnóstico rápido (não edite perfil antes de ler isto)

| Sintoma | Causa provável | Correção |
|---|---|---|
| **Todos** os jogos trocados do mesmo jeito | Calibração do painel (Passo 1) não feita ou feita pela ordem dos botões | Refaça o Passo 1 pela tabela. Não mexa nos perfis |
| Street Fighter com os meios trocados em pares (2↔4, 3↔5) | Xinmotek fiado sequencial usando o preset do Batocera | Calibre pelo Passo 1 ou refaça a fiação pelos nomes |
| Neo Geo certo, mas MK no MAME trocado (ou o contrário) | Um dos dois caminhos de remapeamento não foi aplicado | Na página do ArcaHit, clique **Aplicar no cardápio** e teste de novo; confira se o jogo está no emulador esperado |
| Só **um** jogo trocado | Perfil daquele jogo | Edite só ele na página do ArcaHit (coluna Botões → editar botões) e salve como perfil se quiser reusar |
| Posição 5 ou 6 faz macro estranha no Neo Geo | Botões livres caindo em L2/R2 | Confira se o jogo está no perfil MVS TM; o ArcaHit já manda os livres para L3/R3 primeiro |
| Menu confirma/voltar em botão "estranho" | Normal: confirmar = posição 5 (A), voltar = posição 4 (B) | Nada a corrigir; é a convenção do painel |

## No Windows (teste do ArcaHit antes do TM OS)

A mesma tabela vale no RetroArch do PC: em *Settings → Input → Port 1
Controls*, mapeie Y=posição 1, X=2, L=3, B=4, A=5, R=6 do seu controle (ou
use as teclas equivalentes no teclado para o teste). Depois rode o Passo 2
lançando os jogos pelo ArcaHit (`ArcaHit.exe launch kof98.zip` etc.). Se no
Windows aprovar e no TM OS não, o problema está na calibração do Passo 1 da
máquina, não nos perfis — eles são os mesmos arquivos nos dois lugares.

## O que registrar

Para cada máquina: modelo do encoder, se foi calibrada pela tabela ou fiada
pelos nomes, e o resultado dos 7 testes. Com o mesmo encoder nas próximas
máquinas, a calibração se repete em 2 minutos — ou a fiação pelos nomes
dispensa a calibração.
