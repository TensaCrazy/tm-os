// ArcaHit.exe — lançador Windows do TM ArcaHit.
// Duplo clique: escaneia a pasta roms, abre a página de configuração no
// navegador e mantém o programa rodando. Com argumentos, repassa para o
// arcahit.py (ex.: ArcaHit.exe launch mslug.zip).
package main

import (
	"fmt"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"time"
)

func main() {
	exe, err := os.Executable()
	if err != nil {
		fmt.Println("Erro ao localizar o programa:", err)
		pausar()
		return
	}
	base := filepath.Dir(exe)
	python := filepath.Join(base, "python", "python.exe")
	script := filepath.Join(base, "arcahit.py")

	if _, err := os.Stat(python); err != nil {
		fmt.Println("Python embutido não encontrado em:", python)
		fmt.Println("Extraia o ZIP completo antes de abrir o ArcaHit.exe.")
		pausar()
		return
	}

	// Com argumentos: repassa direto para o arcahit.py e sai com o mesmo código.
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
			fmt.Println("Erro:", err)
			os.Exit(1)
		}
		return
	}

	fmt.Println("TM ArcaHit")
	fmt.Println("Escaneando a pasta roms...")
	scan := exec.Command(python, script, "scan")
	scan.Dir = base
	scan.Stdout = os.Stdout
	scan.Stderr = os.Stderr
	_ = scan.Run()

	status := exec.Command(python, script, "status")
	status.Dir = base
	status.Stdout = os.Stdout
	status.Stderr = os.Stderr
	_ = status.Run()

	fmt.Println()
	fmt.Println("Abrindo a janela do ArcaHit...")
	fmt.Println("Para parar o programa, feche esta janela ou aperte Ctrl+C.")
	fmt.Println()

	web := exec.Command(python, script, "web", "--porta", "8765")
	web.Dir = base
	web.Stdout = os.Stdout
	web.Stderr = os.Stderr
	web.Stdin = os.Stdin
	if err := web.Start(); err != nil {
		fmt.Println("Erro ao iniciar:", err)
		pausar()
		return
	}
	abrirJanela()
	_ = web.Wait()
}

// abrirJanela abre a página do ArcaHit numa janela própria (modo aplicativo
// do Edge/Chrome, sem barra de endereço). Se não achar nenhum dos dois,
// abre no navegador padrão.
func abrirJanela() {
	url := "http://127.0.0.1:8765"
	for i := 0; i < 40; i++ {
		resp, err := http.Get(url)
		if err == nil {
			resp.Body.Close()
			break
		}
		time.Sleep(250 * time.Millisecond)
	}
	candidatos := []string{
		`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`,
		`C:\Program Files\Microsoft\Edge\Application\msedge.exe`,
		`C:\Program Files\Google\Chrome\Application\chrome.exe`,
		`C:\Program Files (x86)\Google\Chrome\Application\chrome.exe`,
	}
	for _, exe := range candidatos {
		if _, err := os.Stat(exe); err == nil {
			cmd := exec.Command(exe, "--app="+url, "--window-size=1150,820")
			if err := cmd.Start(); err == nil {
				return
			}
		}
	}
	_ = exec.Command("rundll32", "url.dll,FileProtocolHandler", url).Start()
}

func pausar() {
	fmt.Println()
	fmt.Println("Aperte Enter para fechar.")
	fmt.Scanln()
}
