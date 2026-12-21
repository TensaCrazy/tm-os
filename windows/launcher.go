// ArcaHit.exe — janela nativa Windows do TM ArcaHit.
// Duplo clique: prepara os emuladores sozinho (primeira vez), mostra a
// lista de jogos com capa e o botão Jogar. Com argumentos, repassa para
// o arcahit.py (ex.: ArcaHit.exe launch mslug.zip).
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"

	"github.com/lxn/walk"
	. "github.com/lxn/walk/declarative"
)

type Jogo struct {
	Arquivo   string `json:"arquivo"`
	Shortname string `json:"shortname"`
	Titulo    string `json:"titulo"`
	Hardware  string `json:"hardware"`
	Ano       string `json:"ano"`
	Emulador  string `json:"emulador"`
	Bios      string `json:"bios_neogeo"`
	Motivo    string `json:"motivo"`
}

type Status struct {
	RetroArch bool   `json:"retroarch"`
	FBNeo     bool   `json:"fbneo"`
	MAME      bool   `json:"mame"`
	Roms      int    `json:"roms"`
	PastaRoms string `json:"pasta_roms"`
}

var (
	base   string
	python string
	script string
)

func rodarPy(args ...string) (string, error) {
	cmd := exec.Command(python, append([]string{script}, args...)...)
	cmd.Dir = base
	out, err := cmd.Output()
	return string(out), err
}

func rodarPyLinhas(args []string, porLinha func(string)) error {
	cmd := exec.Command(python, append([]string{script}, args...)...)
	cmd.Dir = base
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	cmd.Stderr = cmd.Stdout
	if err := cmd.Start(); err != nil {
		return err
	}
	sc := bufio.NewScanner(stdout)
	sc.Buffer(make([]byte, 0, 65536), 1<<20)
	for sc.Scan() {
		porLinha(sc.Text())
	}
	return cmd.Wait()
}

type modeloJogos struct {
	walk.TableModelBase
	jogos []Jogo
}

func (m *modeloJogos) RowCount() int { return len(m.jogos) }
func (m *modeloJogos) Value(row, col int) interface{} {
	j := m.jogos[row]
	switch col {
	case 0:
		return j.Titulo
	case 1:
		return j.Emulador
	case 2:
		if j.Bios == "" {
			return "-"
		}
		return j.Bios
	case 3:
		return j.Ano
	}
	return ""
}

func main() {
	if exe0, err0 := os.Executable(); err0 == nil {
		os.WriteFile(filepath.Join(filepath.Dir(exe0), "arcahit-gui.log"), []byte("ArcaHit iniciado\n"), 0644)
	}
	exe, err := os.Executable()
	if err != nil {
		fmt.Println("Erro ao localizar o programa:", err)
		return
	}
	base = filepath.Dir(exe)
	python = filepath.Join(base, "python", "python.exe")
	script = filepath.Join(base, "arcahit.py")
	if _, err := os.Stat(python); err != nil {
		walk.MsgBox(nil, "ArcaHit", "Python embutido não encontrado.\nExtraia o ZIP completo antes de abrir o ArcaHit.exe.", walk.MsgBoxIconError)
		return
	}
	if len(os.Args) > 1 {
		cmd := exec.Command(python, append([]string{script}, os.Args[1:]...)...)
		cmd.Dir = base
		cmd.Stdout = os.Stdout
		cmd.Stderr = os.Stderr
		cmd.Stdin = os.Stdin
		if err := cmd.Run(); err != nil {
			if ee, ok := err.(*exec.ExitError); ok {
				os.Exit(ee.ExitCode())
			}
			os.Exit(1)
		}
		return
	}
	abrirJanela()
}

func abrirJanela() {
	modelo := &modeloJogos{}
	var mw *walk.MainWindow
	var tabela *walk.TableView
	var statusLbl, logLbl, tituloLbl, motivoLbl *walk.Label
	var progresso *walk.ProgressBar
	var capaView *walk.ImageView
	var comboEmu, comboBios *walk.ComboBox
	var btnJogar *walk.PushButton
	var mu sync.Mutex
	selecionado := -1
	// atualizandoCombos bloqueia os handlers dos combos enquanto a
	// janela só está mostrando os valores do jogo selecionado.
	// Sem isso, SetCurrentIndex dispara OnCurrentIndexChanged como
	// se o usuário tivesse trocado o valor: num jogo que não é
	// Neo Geo, a BIOS vazia virava "MVS_EUR", o comando bios
	// falhava, a lista recarregava, a seleção sumia e o botão
	// Jogar não fazia nada.
	atualizandoCombos := false

	atualizarStatus := func(txt string) {
		mw.Synchronize(func() { statusLbl.SetText(txt) })
	}
	atualizarLog := func(txt string) {
		mw.Synchronize(func() { logLbl.SetText(txt) })
	}

	var mostrarCapa func(*Jogo)

	carregarCatalogo := func() {
		out, err := rodarPy("catalogo-json")
		if err != nil {
			atualizarLog("Erro ao escanear: " + err.Error())
			return
		}
		var jogos []Jogo
		if err := json.Unmarshal([]byte(out), &jogos); err != nil {
			atualizarLog("Erro ao ler o catálogo.")
			return
		}
		mw.Synchronize(func() {
			// Preserva o jogo selecionado ao recarregar a lista
			// (troca de emulador/BIOS, envio de jogos, atualizar).
			// PublishRowsReset zera a seleção da tabela; sem
			// restaurar, o botão Jogar ficava sem jogo.
			mu.Lock()
			idxAnterior := selecionado
			mu.Unlock()
			arquivoAnterior := ""
			if idxAnterior >= 0 && idxAnterior < len(modelo.jogos) {
				arquivoAnterior = modelo.jogos[idxAnterior].Arquivo
			}
			modelo.jogos = jogos
			modelo.PublishRowsReset()
			statusLbl.SetText(fmt.Sprintf("%d jogo(s) na pasta roms", len(jogos)))
			novoIdx := -1
			for i, j := range jogos {
				if j.Arquivo == arquivoAnterior {
					novoIdx = i
					break
				}
			}
			mu.Lock()
			selecionado = novoIdx
			mu.Unlock()
			if novoIdx >= 0 {
				_ = tabela.SetCurrentIndex(novoIdx)
				mostrarCapa(&modelo.jogos[novoIdx])
			} else if btnJogar != nil {
				btnJogar.SetEnabled(false)
			}
		})
	}

	mostrarCapa = func(j *Jogo) {
		capa := filepath.Join(base, "capas", j.Shortname+".png")
		mw.Synchronize(func() {
			if img, err := walk.NewImageFromFile(capa); err == nil {
				capaView.SetImage(img)
			} else {
				capaView.SetImage(nil)
			}
			tituloLbl.SetText(j.Titulo)
			motivoLbl.SetText(j.Motivo)
			atualizandoCombos = true
			_ = comboEmu.SetCurrentIndex(indiceDe([]string{"fbneo", "mame", "ignorar"}, j.Emulador))
			if j.Bios == "" {
				// Jogo que não é Neo Geo: combo vazio e
				// desligado, nunca "MVS_EUR" disfarçado.
				_ = comboBios.SetCurrentIndex(-1)
			} else {
				_ = comboBios.SetCurrentIndex(indiceDe([]string{"MVS_EUR", "MVS_USA", "MVS_JAP", "AES_EUR", "AES_JAP", "UNIBIOS", "DIPSWITCH"}, j.Bios))
			}
			atualizandoCombos = false
			comboBios.SetEnabled(j.Bios != "")
			btnJogar.SetEnabled(j.Emulador != "ignorar")
		})
	}

	prepararSePreciso := func() {
		out, err := rodarPy("status-json")
		var st Status
		if err == nil {
			_ = json.Unmarshal([]byte(out), &st)
		}
		if st.RetroArch && st.FBNeo && st.MAME {
			atualizarStatus("Emuladores prontos: RetroArch + FBNeo + MAME")
			carregarCatalogo()
			go func() {
				_ = rodarPyLinhas([]string{"capas"}, func(string) {})
				mu.Lock()
				idx := selecionado
				mu.Unlock()
				if idx >= 0 && idx < len(modelo.jogos) {
					mostrarCapa(&modelo.jogos[idx])
				}
			}()
			return
		}
		atualizarStatus("Primeira vez: preparando os emuladores (só acontece uma vez)...")
		mw.Synchronize(func() { progresso.SetVisible(true) })
		_ = rodarPyLinhas([]string{"preparar"}, func(linha string) {
			atualizarLog(linha)
		})
		mw.Synchronize(func() { progresso.SetVisible(false) })
		atualizarStatus("Emuladores prontos: RetroArch + FBNeo + MAME")
		carregarCatalogo()
		go func() { _ = rodarPyLinhas([]string{"capas"}, func(string) {}) }()
	}

	jogar := func() {
		mu.Lock()
		idx := selecionado
		mu.Unlock()
		if idx < 0 || idx >= len(modelo.jogos) {
			// Último recurso: a seleção visível da tabela.
			// Nunca sair em silêncio — era assim que o botão
			// Jogar "não fazia nada" sem explicar.
			if tabela != nil {
				idx = tabela.CurrentIndex()
			}
		}
		if idx < 0 || idx >= len(modelo.jogos) {
			atualizarLog("Selecione um jogo na lista antes de clicar em Jogar.")
			return
		}
		j := modelo.jogos[idx]
		atualizarLog("Abrindo " + j.Titulo + " no " + strings.ToUpper(j.Emulador) + "...")
		go func() {
			cmd := exec.Command(python, script, "launch", j.Arquivo)
			cmd.Dir = base
			_ = cmd.Start()
		}()
	}

	enviarJogos := func() {
		dlg := new(walk.FileDialog)
		dlg.Title = "Enviar jogos para o ArcaHit"
		dlg.Filter = "ROMs de arcade (*.zip;*.7z)|*.zip;*.7z"
		if ok, err := dlg.ShowOpenMultiple(mw); err != nil || !ok {
			return
		}
		romsDir := filepath.Join(base, "roms")
		_ = os.MkdirAll(romsDir, 0o755)
		for _, f := range dlg.FilePaths {
			if err := copiarArquivo(f, filepath.Join(romsDir, filepath.Base(f))); err != nil {
				atualizarLog("Erro ao copiar " + filepath.Base(f))
			}
		}
		atualizarLog("Jogos enviados. Atualizando a lista...")
		go carregarCatalogo()
	}

	os.WriteFile(filepath.Join(base, "arcahit-gui.log"), []byte("ArcaHit iniciado; preparando janela\n"), 0644)
	icone, _ := walk.NewIconFromResourceId(1)
	if icone == nil {
		icone, _ = walk.NewIconFromResourceId(101)
	}
	errJanela := MainWindow{
		AssignTo: &mw,
		Title:    "ArcaHit",
		MinSize:  Size{Width: 980, Height: 620},
		Size:     Size{Width: 1080, Height: 680},
		Layout:   VBox{},
		Children: []Widget{
			Label{AssignTo: &statusLbl, Text: "TM ArcaHit"},
			HSplitter{
				Children: []Widget{
					TableView{
						AssignTo: &tabela,
						Model:    modelo,
						Columns: []TableViewColumn{
							{Title: "Jogo", Width: 380},
							{Title: "Emulador", Width: 90},
							{Title: "BIOS", Width: 90},
							{Title: "Ano", Width: 60},
						},
						OnCurrentIndexChanged: func() {
							idx := tabela.CurrentIndex()
							mu.Lock()
							selecionado = idx
							mu.Unlock()
							if idx >= 0 && idx < len(modelo.jogos) {
								mostrarCapa(&modelo.jogos[idx])
							} else if btnJogar != nil {
								btnJogar.SetEnabled(false)
							}
						},
						OnItemActivated: func() { jogar() },
					},
					Composite{
						Layout: VBox{},
						Children: []Widget{
							ImageView{AssignTo: &capaView, MinSize: Size{Width: 260, Height: 260}, Mode: ImageViewModeShrink},
							Label{AssignTo: &tituloLbl, Text: "Selecione um jogo"},
							Label{AssignTo: &motivoLbl, Text: ""},
							Label{Text: "Emulador:"},
							ComboBox{
								AssignTo: &comboEmu,
								Model:    []string{"fbneo", "mame", "ignorar"},
								OnCurrentIndexChanged: func() {
									if atualizandoCombos {
										return
									}
									mu.Lock()
									idx := selecionado
									mu.Unlock()
									if idx < 0 || idx >= len(modelo.jogos) {
										return
									}
									ci := comboEmu.CurrentIndex()
									if ci < 0 || ci >= 3 {
										return
									}
									j := modelo.jogos[idx]
									novo := []string{"fbneo", "mame", "ignorar"}[ci]
									if novo != j.Emulador {
										go func() {
											_, _ = rodarPy("set", j.Arquivo, novo)
											carregarCatalogo()
										}()
									}
								},
							},
							Label{Text: "BIOS Neo Geo:"},
							ComboBox{
								AssignTo: &comboBios,
								Model:    []string{"MVS_EUR", "MVS_USA", "MVS_JAP", "AES_EUR", "AES_JAP", "UNIBIOS", "DIPSWITCH"},
								OnCurrentIndexChanged: func() {
									if atualizandoCombos {
										return
									}
									mu.Lock()
									idx := selecionado
									mu.Unlock()
									if idx < 0 || idx >= len(modelo.jogos) {
										return
									}
									ci := comboBios.CurrentIndex()
									if ci < 0 || ci >= 7 {
										return
									}
									j := modelo.jogos[idx]
									if j.Bios == "" {
										return
									}
									novo := []string{"MVS_EUR", "MVS_USA", "MVS_JAP", "AES_EUR", "AES_JAP", "UNIBIOS", "DIPSWITCH"}[ci]
									if novo != j.Bios {
										go func() {
											_, _ = rodarPy("bios", j.Arquivo, novo)
											carregarCatalogo()
										}()
									}
								},
							},
							PushButton{
								AssignTo:  &btnJogar,
								Text:      "▶  Jogar",
								MinSize:   Size{Height: 44},
								OnClicked: func() { jogar() },
							},
							PushButton{Text: "Enviar jogos...", OnClicked: func() { enviarJogos() }},
							PushButton{Text: "Atualizar lista", OnClicked: func() { go carregarCatalogo() }},
						},
					},
				},
			},
			ProgressBar{AssignTo: &progresso, Visible: false, MarqueeMode: true},
			Label{AssignTo: &logLbl, Text: ""},
		},
	}.Create()
	if mw != nil {
		os.WriteFile(filepath.Join(base, "arcahit-gui.log"), []byte("ArcaHit iniciado; janela criada\n"), 0644)
		if btnJogar != nil {
			btnJogar.SetEnabled(false)
		}
		if icone != nil {
			mw.SetIcon(icone)
		}
		go prepararSePreciso()
		mw.Run()
	} else {
		msg := "MainWindow.Create retornou sem janela (mw nil)\n"
		if errJanela != nil {
			msg = "Erro ao criar a janela: " + errJanela.Error() + "\n"
		}
		_ = os.WriteFile(filepath.Join(base, "arcahit-gui.log"), []byte(msg), 0o644)
		walk.MsgBox(nil, "ArcaHit", "Não consegui abrir a janela do ArcaHit.\nDetalhes em arcahit-gui.log, na pasta do programa.", walk.MsgBoxIconError)
	}
}

func indiceDe(lista []string, valor string) int {
	for i, v := range lista {
		if v == valor {
			return i
		}
	}
	return 0
}

func copiarArquivo(origem, destino string) error {
	in, err := os.Open(origem)
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.Create(destino)
	if err != nil {
		return err
	}
	defer out.Close()
	_, err = io.Copy(out, in)
	return err
}
