"""Ponto de entrada do executável (Windows e Mac): inicia o servidor local e abre a janela do programa.

- Escuta só em 127.0.0.1.
- Abre em janela própria (pywebview). Se não der, cai para o navegador.
- Se já houver uma instância rodando, traz a janela dela para a frente.
- Se a porta estiver ocupada por outro programa, usa a próxima livre.
"""
import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

from .core import config


def _porta_livre(inicio: int) -> int:
    for porta in range(inicio, inicio + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((config.HOST, porta)) != 0:  # ninguém escutando -> livre
                return porta
    raise RuntimeError("Não encontrei uma porta livre entre %d e %d." % (inicio, inicio + 49))


def _ja_rodando(porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{config.HOST}:{porta}/api/health", timeout=1.5) as r:
            return bool(json.load(r).get("ok"))
    except Exception:
        return False


def _abrir_quando_pronto(url: str, porta: int) -> None:
    for _ in range(80):
        if _ja_rodando(porta):
            webbrowser.open(url)
            return
        time.sleep(0.25)


def _sem_console() -> None:
    """No executável sem janela preta não existe tela de texto: tudo o que seria impresso vai para um arquivo."""
    if sys.stdout is None or sys.stderr is None:
        config.garantir_pastas()
        f = open(config.PASTA_LOGS / "programa.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f


def _chamar_instancia(porta: int) -> None:
    """O programa já está aberto: traz a janela dele para a frente (ou abre o navegador)."""
    url = f"http://{config.HOST}:{porta}"
    try:
        req = urllib.request.Request(url + "/api/janela/focar", data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            if json.load(r).get("ok"):
                return
    except Exception:
        pass
    webbrowser.open(url)


def _servir_em_segundo_plano(porta: int):
    import uvicorn
    from .main import app
    servidor = uvicorn.Server(uvicorn.Config(app, host=config.HOST, port=porta, log_config=None, access_log=False))
    fio = threading.Thread(target=servidor.run, daemon=True)
    fio.start()
    return servidor, fio


def _avisar_navegador(url: str) -> None:
    """Plano B (a janela própria não abriu): usa o navegador e, no Windows sem console, oferece como encerrar."""
    webbrowser.open(url)
    if os.name == "nt" and config.EMPACOTADO:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            None, "Não consegui abrir a janela própria, então abri o programa no navegador:\n" + url +
            "\n\nQuando terminar de usar, clique em OK para encerrar.", "Biscuit 3D Studio", 0x40)


def principal() -> None:
    _sem_console()
    inicio = config.PORTA
    if _ja_rodando(inicio):
        print("O Biscuit 3D Studio já está aberto.")
        _chamar_instancia(inicio)
        return
    porta = _porta_livre(inicio)
    config.PORTA = porta
    url = f"http://{config.HOST}:{porta}"
    from .versao import VERSAO
    print(f"Biscuit 3D Studio {VERSAO} em {url}")
    print("Seus arquivos ficam em:", config.PASTA_DADOS, flush=True)
    sem_navegador = os.environ.pop("B3D_SEM_NAVEGADOR", None)  # usado pela atualização e pelos testes

    from .services import janela
    if janela.disponivel():
        servidor, fio = _servir_em_segundo_plano(porta)
        for _ in range(120):
            if _ja_rodando(porta):
                break
            time.sleep(0.25)
        try:
            janela.abrir(url)  # só volta quando a pessoa fecha a janela
        except Exception as e:
            print("Não consegui abrir a janela própria:", e, flush=True)
            _avisar_navegador(url)
            if not (os.name == "nt" and config.EMPACOTADO):
                fio.join()
        servidor.should_exit = True
        fio.join(5)
        return

    print("Abra no navegador:", url, "(para encerrar: Ctrl+C ou feche esta janela)", flush=True)
    if not sem_navegador and not os.environ.get("B3D_SEM_JANELA"):
        threading.Thread(target=_abrir_quando_pronto, args=(url, porta), daemon=True).start()

    import uvicorn
    from .main import app
    uvicorn.run(app, host=config.HOST, port=porta, log_config=None, access_log=False)


if __name__ == "__main__":
    try:
        principal()
    except KeyboardInterrupt:
        pass
