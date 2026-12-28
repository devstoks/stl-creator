"""Versão do programa. No executável, o GitHub Actions grava `_versao.py` com a tag da release (ex.: v0.6.0)."""
try:
    from ._versao import VERSAO  # gerado no build; não fica no git
except ImportError:  # rodando pelo código-fonte (desenvolvimento)
    VERSAO = "dev"

REPOSITORIO = "devstoks/stl-creator"  # de onde vêm as atualizações (releases públicas no GitHub)


def numero(v: str):
    """'v0.6.10' -> (0, 6, 10). Versões de desenvolvimento valem (0,): qualquer release é mais nova."""
    v = (v or "").strip().lstrip("vV")
    partes = []
    for p in v.split("."):
        digitos = "".join(ch for ch in p if ch.isdigit())
        if not digitos:
            break
        partes.append(int(digitos))
    return tuple(partes) or (0,)
