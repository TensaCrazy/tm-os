# TM ArcaHit — roteiro do primeiro teste no Windows

Tempo estimado: 10 minutos (mais o download dos emuladores, ~300 MB, na primeira vez).

## Preparação — abrir a pasta e clicar em executar

- [ ] Extrair `tm-arcahit-windows.zip` numa pasta (ex.: `C:\TM-ArcaHit`). Não rodar de dentro do ZIP.
- [ ] Duplo clique em `ArcaHit.exe`. Na página que abrir, clique em **Instalar emuladores** — o ArcaHit baixa o RetroArch, o core FBNeo e o MAME das fontes oficiais e deixa tudo pronto na própria pasta. (Se você já tem RetroArch/MAME instalados, ele reconhece e não baixa de novo.)
- [ ] Colocar na pasta `roms` do ArcaHit: `neogeo.zip` (BIOS) + 5 jogos de teste: `mslug.zip`, `kof98.zip`, `ssriders.zip`, `mk2.zip`, `sfa3.zip`. Também dá para enviar pela própria página, no botão **Enviar jogos**.

## Teste

- [ ] **1. Abrir:** duplo clique em `ArcaHit.exe`. Esperado: janela preta escaneia as ROMs e o navegador abre em `http://127.0.0.1:8765` com a tabela de jogos.
  - Se o Windows mostrar o SmartScreen ("O Windows protegeu o computador"): *Mais informações → Executar assim mesmo*. O executável não é assinado, é normal ele perguntar. Se mesmo assim bloquear, use o `ArcaHit.bat`.
- [ ] **2. Conferir as recomendações:** esperado — Metal Slug, KOF '98 e Sunset Riders em **FBNeo**; Mortal Kombat II em **MAME**; `neogeo.zip` marcado como ignorar (é BIOS).
- [ ] **3. Jogar no FBNeo:** na página, clique em **▶ Jogar** na linha do Metal Slug. Esperado: RetroArch abre o Metal Slug em modo MVS (tela "Insert Coin"). Ficha = tecla Shift direito (Select) ou Select do controle; Start = Enter.
- [ ] **4. Trocar para AES:** na página, mude a BIOS do Metal Slug para `AES_JAP`, clique em Salvar e lance de novo. Esperado: modo console caseiro — sem "Insert Coin", com tela de opções. Volte para `MVS_EUR` depois.
- [ ] **5. Jogar no MAME:** clique em **▶ Jogar** na linha do Mortal Kombat II. Esperado: MAME abre o Mortal Kombat II. Ficha = tecla 5 (jogador 1), 6 (jogador 2).
- [ ] **6. Trocar um emulador na mão:** na página, mude o Sunset Riders para MAME, salve e lance. Esperado: abre no MAME. (Depois volte para FBNeo se rodar melhor nele.)
- [ ] **7. Testar os botões por jogo:** primeiro calibre o controle no RetroArch pela tabela da folha `CALIBRACAO-PAINEL-6-BOTOES.md` (*Settings → Input → Port 1 Controls*: Y=posição 1, X=2, L=3, B=4, A=5, R=6). Depois lance `kof98.zip` (A B C em cima, D na posição 4 embaixo), `sfa3.zip` (socos em cima, chutes embaixo) e `mk2.zip` (HP Block HK em cima, LP LK embaixo, posição 6 sem ação). Esperado: cada botão na posição da folha. Se todos os jogos estiverem trocados do mesmo jeito, é a calibração do RetroArch, não o perfil do jogo.

## Se algo der errado

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| "Binário não encontrado: retroarch.exe" | Emuladores ainda não instalados | Na página do ArcaHit, clique em **Instalar emuladores** (ou rode `ArcaHit.exe preparar` no terminal) |
| RetroArch abre mas diz que falta o core | Core FBNeo não baixado | Rode `ArcaHit.exe preparar` de novo; se persistir, no RetroArch: *Online Updater → Core Downloader → Arcade (FinalBurn Neo)* |
| Jogo não abre / volta para a lista | Romset não casa com a versão do emulador | Confira se o romset é o do FBNeo ou o do MAME da versão instalada; teste o mesmo jogo no outro emulador pela página |
| Neo Geo não abre | Falta `neogeo.zip` ou BIOS incompatível | Coloque o `neogeo.zip` na pasta `roms`; para AES/UniBIOS, a BIOS precisa estar dentro dele |
| Página não abre / porta ocupada | Outro programa na porta 8765 | Rode `ArcaHit.exe web --porta 8766` no terminal e abra `http://127.0.0.1:8766` |
| Windows bloqueou o .exe | SmartScreen/antivírus | *Mais informações → Executar assim mesmo*, ou use o `ArcaHit.bat` |
| Botões trocados em todos os jogos | Calibração do controle no RetroArch fora da tabela do painel | Recalibre em *Settings → Input → Port 1 Controls* pela folha `CALIBRACAO-PAINEL-6-BOTOES.md` (Y=1, X=2, L=3, B=4, A=5, R=6) |

## O que me mandar depois do teste

1. Foto ou print da tabela de jogos na página (quais emuladores ele recomendou para as suas ROMs).
2. Quais jogos abriram e quais não abriram, com o texto exato do erro se houver.
3. Sua impressão jogando: MK2 rodou melhor no MAME ou no FBNeo na sua máquina? Sunset Riders liso?
4. A troca MVS → AES funcionou no Metal Slug?
5. Os botões do passo 7 bateram com a folha (KOF '98 com D embaixo, SFA3 socos em cima, MK2 no layout clássico)? Se algo trocou, em qual jogo e qual posição fez o quê?

Com isso eu fecho a matriz FBNeo x MAME dos seus jogos e ajusto o que precisar no programa.
