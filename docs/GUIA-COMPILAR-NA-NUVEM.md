# TM OS — compilar na nuvem (VM por hora)

Existe sim serviço para isso: uma **máquina virtual na nuvem cobrada por
hora**. Você cria a VM, compila o TM OS nela em algumas horas, baixa a
imagem pronta e apaga a VM. Custo total estimado da primeira compilação:
**menos de R$ 10**.

## Opção recomendada: Hetzner Cloud

- Site: https://www.hetzner.com/cloud — conta com cartão ou PayPal.
  **Crie a conta antes do dia da compilação:** na primeira conta a
  Hetzner pode pedir verificação de identidade, e isso pode levar horas.
- Servidor: **CCX33** — 8 vCPUs dedicados, 32 GB de RAM, 240 GB de disco
  NVMe. Preço reconferido em 20/12/2026: **€ 0,189/hora** na região de
  Helsinki (HEL1), cobrado por hora e limitado ao teto mensal
  (€ 117,99/mês). Em Nuremberg (NBG1) o mesmo plano sai mais caro
  (€ 138,99/mês) — escolha **HEL1**. Preços sem IVA europeu; no cartão
  brasileiro pode incidir IOF de compra internacional.
- Sistema: **Ubuntu 24.04**.
- Estimativa: a primeira compilação leva de 2 a 5 horas nessa máquina
  (kernel + Mesa + RetroArch + MAME, cache frio). Custo: **€ 0,40 a
  € 1,00**. Compilações seguintes reaproveitam o cache e são bem mais
  rápidas — se quiser preservar o cache sem pagar a VM ligada, um
  snapshot do disco custa cerca de € 0,011 por GB/mês.

## Passo a passo

1. Crie a conta na Hetzner e um projeto (ex.: "TM GAMES").
2. Crie o servidor CCX33 (HEL1, Ubuntu 24.04). Na tela de criação, adicione
   **duas chaves SSH**: a sua e a do Muse (para eu compilar daqui, se você
   quiser):
   `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMX17ezm0OcDhQ7sy2+nkS4JZ5SQSw00KZ4se7Lyz//v hatch`
3. Com o servidor criado, anote o IP público dele.
4. **Dois caminhos a partir daqui:**
   - **Eu compilo para você:** me passe o IP e eu entro por SSH, envio o
     pacote de fontes, rodo a compilação, acompanho até o fim e te entrego
     a imagem `.img.gz` pronta para gravar. Você só apaga a VM no fim
     (ou eu apago com o seu ok, se a conta permitir pela API).
   - **Você compila:** conecte por SSH (`ssh root@SEU-IP`), envie o
     `tm-os-fontes.tar.gz` (`scp tm-os-fontes.tar.gz root@SEU-IP:`) e rode:
     ```bash
     tar xzf tm-os-fontes.tar.gz
     cd tm-os-fontes
     tmux new -s tmos   # para a compilação sobreviver a desconexões
     bash compilar-tm-os.sh
     ```
     O script confere RAM/disco, instala Docker, baixa o Batocera na
     **versão travada** contra a qual o board TM foi validado
     (commit `fbbdd380`), aplica o board e o overlay TM, **confere a
     configuração final antes de compilar** (só FBNeo + MAME + Python;
     se algo sair do esperado ele para na hora, sem gastar horas),
     compila com log em `build-tm-os.log` e mostra o caminho da imagem.
     Se a conexão cair ou o build parar no meio, rode o script de novo:
     ele reaproveita o que já compilou. O alvo padrão é o PC (`x86_64`);
     para Raspberry Pi: `bash compilar-tm-os.sh bcm2712` (Pi 5),
     `bcm2711` (Pi 4), `bcm2837` (Pi 3) ou `todos`.
5. Baixe a imagem: `scp root@SEU-IP:/root/tm-os-fontes/batocera.linux/output/x86_64-tmgames/images/*.img.gz .`
6. Grave num pendrive/SSD de teste com balenaEtcher ou Rufus e boote numa
   máquina da TM GAMES (roteiro de conferência no `PLANO-TM-OS.md`).
   Ao ligar, a máquina cai direto no cardápio **TM ARCADE** (lista única;
   os emuladores ficam escondidos por baixo). Para o operador destravar
   o quiosque: no menu principal (START na lista), aperte rápido
   **direita, baixo, baixo, direita, baixo, direita** no controle
   (ou Esc, Enter, Enter, Esc, Enter, Esc no teclado). Se esquecer,
   apague a linha `UIMode` de
   `/userdata/system/configs/emulationstation/es_settings.cfg`.
   Para atualizar o cardápio depois de mexer nas ROMs: página do ArcaHit
   na rede local (porta 8765) → **Aplicar no cardápio**.
7. **Apague o servidor** no painel da Hetzner para parar a cobrança.

## Outras opções (e por que não são a recomendada)

| Opção | Serve? | Observação |
|---|---|---|
| GitHub Actions (grátis) | Não | Os runners gratuitos têm pouco disco livre (dezenas de GB); a árvore de build passa de 100 GB. Runners maiores pagos custam mais por minuto que a Hetzner. |
| Oracle Cloud Always Free | Talvez | Grátis para sempre (4 núcleos ARM, 24 GB, 200 GB), mas o processador é ARM e o contêiner de build do Batocera é x86_64 — risco de incompatibilidade/lentidão. |
| AWS / Google Cloud / Azure | Sim | Funcionam, mas a mesma máquina custa várias vezes o preço da Hetzner por hora. |
| PC local com Linux | Sim | Dual boot ou VM Linux forte no seu PC: custo zero, mas prende a máquina por horas e pede os mesmos 12 GB/150 GB. |

## Segurança

- A chave SSH acima é pública (só serve para me deixar entrar; não expõe
  nada seu). Depois da compilação, apague a VM — a chave morre com ela.
- A VM de build não guarda ROMs nem dados das máquinas: só o código-fonte
  do sistema. A imagem gerada também não contém ROMs.
- Nunca rode a compilação numa VM com dados importantes: o script instala
  pacotes e usa o disco todo.
