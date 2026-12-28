"""Atualização automática do executável pelas releases públicas do GitHub.

Fluxo: a interface pergunta se há versão nova (verificar) -> a pessoa clica em Atualizar (iniciar) ->
o programa baixa o .zip da release em segundo plano, confere e extrai numa pasta temporária ->
grava um pequeno script que espera este programa fechar, copia os arquivos novos por cima da pasta do
programa e abre a versão nova -> o programa se encerra. Os projetos e perfis (pasta Biscuit3D) não são tocados.

Só funciona no executável (Windows; Mac em teste). Pelo código-fonte, atualize com `git pull`.
Sem internet, a verificação só falha em silêncio: o programa continua funcionando normalmente.
"""
from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, Optional

from ..core import config
from ..versao import REPOSITORIO, VERSAO, numero

log = logging.getLogger("b3d.atualizacao")
SISTEMA = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
NOME_ZIP = f"Biscuit3DStudio-{SISTEMA}.zip"
API_ULTIMA = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"

_estado: Dict = {"fase": "parado", "progresso": 0, "mensagem": "", "erro": ""}
_trava = threading.Lock()


def _abrir(url: str, timeout: float):
    req = urllib.request.Request(url, headers={"User-Agent": "Biscuit3DStudio", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context())


def _buscar_ultima() -> Dict:
    with _abrir(API_ULTIMA, 6) as r:
        return json.load(r)


def verificar(buscar=_buscar_ultima) -> Dict:
    """Compara a versão instalada com a última release. Nunca levanta erro (sem internet = sem atualização)."""
    base = {"atual": VERSAO, "empacotado": config.EMPACOTADO, "disponivel": False}
    if os.environ.get("B3D_SEM_ATUALIZACAO"):
        return {**base, "motivo": "desativado"}
    try:
        rel = buscar()
    except Exception as e:  # sem internet, GitHub fora, limite de consultas...
        log.info("Não deu para verificar atualização: %s", e)
        return {**base, "motivo": "sem_conexao"}
    tag = rel.get("tag_name") or ""
    ativo = next((a for a in rel.get("assets", []) if a.get("name") == NOME_ZIP), None)
    nova = numero(tag) > numero(VERSAO)
    return {**base, "nova": tag, "notas": (rel.get("body") or "")[:2000], "publicada_em": rel.get("published_at"),
            "url": ativo.get("browser_download_url") if ativo else None, "tamanho": ativo.get("size") if ativo else None,
            "disponivel": bool(nova and ativo and config.EMPACOTADO),
            "motivo": None if (nova and ativo and config.EMPACOTADO) else
                      ("desenvolvimento" if nova and not config.EMPACOTADO else
                       "sem_arquivo" if nova and not ativo else "em_dia")}


def estado() -> Dict:
    return dict(_estado)


def _set(**kw):
    with _trava:
        _estado.update(kw)


def pasta_programa() -> Path:
    return Path(sys.executable).resolve().parent


def iniciar(info: Optional[Dict] = None) -> Dict:
    """Começa a baixar e instalar em segundo plano. Retorna o estado inicial."""
    if not config.EMPACOTADO:
        raise ValueError("A atualização automática só funciona no programa instalado (executável).")
    if _estado["fase"] in ("baixando", "instalando", "reiniciando"):
        return estado()
    info = info or verificar()
    if not info.get("disponivel"):
        raise ValueError("Não há atualização disponível agora.")
    _set(fase="baixando", progresso=0, mensagem=f"Baixando a versão {info['nova']}…", erro="", nova=info["nova"])
    threading.Thread(target=_trabalho, args=(info,), daemon=True).start()
    return estado()


def _trabalho(info: Dict) -> None:
    try:
        tmp = Path(tempfile.mkdtemp(prefix="b3d_atualizacao_"))
        arq = tmp / NOME_ZIP
        with _abrir(info["url"], 30) as r, open(arq, "wb") as f:
            total = int(r.headers.get("Content-Length") or info.get("tamanho") or 0)
            feito = 0
            while True:
                bloco = r.read(256 * 1024)
                if not bloco:
                    break
                f.write(bloco)
                feito += len(bloco)
                if total:
                    _set(progresso=min(99, int(feito * 100 / total)))
        if info.get("tamanho") and arq.stat().st_size != info["tamanho"]:
            raise RuntimeError("O download veio incompleto. Tente de novo.")
        _set(fase="instalando", progresso=100, mensagem="Preparando a instalação…")
        novo = tmp / "novo"
        with zipfile.ZipFile(arq) as z:
            z.extractall(novo)
        origem = novo / "Biscuit3DStudio"  # o zip tem a pasta Biscuit3DStudio/ dentro
        exe = "Biscuit3DStudio.exe" if SISTEMA == "windows" else "Biscuit3DStudio"
        if not (origem / exe).exists():
            raise RuntimeError("O arquivo baixado não tem o programa esperado.")
        script = _escrever_script(origem, pasta_programa(), exe, tmp)
        _set(fase="reiniciando", mensagem="Instalando e abrindo a versão nova…")
        _rodar_script(script)
        threading.Timer(1.0, lambda: os._exit(0)).start()  # fecha para o script poder trocar os arquivos
    except Exception as e:
        log.exception("Falha na atualização")
        _set(fase="erro", erro=str(e), mensagem="A atualização não deu certo. O programa atual continua funcionando.")


def _escrever_script(origem: Path, destino: Path, exe: str, tmp: Path) -> Path:
    pid = os.getpid()
    if SISTEMA == "windows":
        s = tmp / "atualizar.bat"
        s.write_text(f"""@echo off
chcp 65001 >nul
title Atualizando o Biscuit 3D Studio
echo Atualizando o Biscuit 3D Studio... nao feche esta janela.
:espera
tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul
if not errorlevel 1 (
  timeout /t 1 /nobreak >nul
  goto espera
)
robocopy "{origem}" "{destino}" /E /R:10 /W:1 /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
  echo.
  echo Nao foi possivel copiar os arquivos novos. Feche o programa e tente de novo.
  pause
  exit /b 1
)
set B3D_SEM_NAVEGADOR=1
start "" "{destino}\\{exe}"
rmdir /s /q "{tmp}" 2>nul
""", encoding="utf-8")
        return s
    s = tmp / "atualizar.sh"
    s.write_text(f"""#!/bin/sh
while kill -0 {pid} 2>/dev/null; do sleep 1; done
cp -R "{origem}/." "{destino}/" || exit 1
chmod +x "{destino}/{exe}"
B3D_SEM_NAVEGADOR=1 nohup "{destino}/{exe}" >/dev/null 2>&1 &
rm -rf "{tmp}"
""", encoding="utf-8")
    s.chmod(0o755)
    return s


def _rodar_script(script: Path) -> None:
    if SISTEMA == "windows":
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
        subprocess.Popen(["cmd", "/c", str(script)], creationflags=flags, close_fds=True)
    else:
        subprocess.Popen(["/bin/sh", str(script)], start_new_session=True, close_fds=True)
