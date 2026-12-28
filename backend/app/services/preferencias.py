"""Preferências da pessoa (tema, tutorial), guardadas em um arquivo na pasta de dados.

Fica no servidor, e não na tela, porque a porta pode mudar e assim a escolha não se perde.
"""
from __future__ import annotations

import json
from typing import Dict

from ..core import config

TEMAS = ("claro", "escuro")


def _arquivo():
    return config.PASTA_DADOS / "preferencias.json"


def ler() -> Dict:
    """tema None = ainda não perguntamos."""
    try:
        dados = json.loads(_arquivo().read_text("utf-8"))
    except (OSError, ValueError):
        dados = {}
    tema = dados.get("tema")
    return {"tema": tema if tema in TEMAS else None, "tutorial_visto": bool(dados.get("tutorial_visto"))}


def guardar(mudancas: Dict) -> Dict:
    atual = ler()
    if mudancas.get("tema") in TEMAS:
        atual["tema"] = mudancas["tema"]
    if mudancas.get("tutorial_visto") is not None:
        atual["tutorial_visto"] = bool(mudancas["tutorial_visto"])
    config.PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    _arquivo().write_text(json.dumps(atual), "utf-8")
    return atual
