"""Janela própria do programa (pywebview): o Biscuit 3D Studio abre como aplicativo, não no navegador.

No Windows usa o WebView2 (já vem no Windows 10/11); no Mac, o WebKit do sistema.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from ..core import config
from . import preferencias

log = logging.getLogger("b3d.janela")
TITULO = "Biscuit 3D Studio"
FUNDO = {"claro": "#F3E9DC", "escuro": "#141013"}
_janela = None


def disponivel() -> bool:
    if os.environ.get("B3D_SEM_JANELA"):
        return False
    try:
        import webview  # noqa: F401
        return True
    except Exception as e:
        log.warning("pywebview indisponível: %s", e)
        return False


def focar() -> bool:
    """Traz a janela para a frente (quando a pessoa clica no ícone com o programa já aberto)."""
    if _janela is None:
        return False
    try:
        _janela.restore()
        _janela.show()
        return True
    except Exception as e:
        log.warning("Não consegui trazer a janela para a frente: %s", e)
        return False


def abrir(url: str) -> None:
    """Abre a janela e só volta quando ela é fechada. Precisa rodar na thread principal."""
    global _janela
    import webview

    webview.settings["ALLOW_DOWNLOADS"] = True  # botões "Baixar" abrem o "Salvar como"
    _janela = webview.create_window(TITULO, url, width=1320, height=860, min_size=(900, 620), maximized=True,
                                    background_color=FUNDO[preferencias.ler()["tema"] or "claro"], text_select=False)
    marcador = os.environ.get("B3D_TESTE_JANELA")
    if marcador:  # teste automático no GitHub: confere que a janela carrega a tela e fecha
        def _testar():
            try:
                achou = _janela.evaluate_js("!!document.querySelector('#root > *')")
                if achou:
                    Path(config.PASTA_DADOS / "janela_ok.txt").write_text("ok", "utf-8")
            finally:
                _janela.destroy()
        _janela.events.loaded += _testar
    webview.start(private_mode=False, storage_path=str(config.PASTA_DADOS / "janela"))
    _janela = None
