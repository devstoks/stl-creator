"""Projetos em pastas locais: original, contornos, estado e modelos gerados."""
import json
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Dict, List

from ...core import config


def _seguro(nome: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", nome).strip("-.")
    s = s[:60] or "projeto"
    if s.split(".")[0].upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                                   *(f"LPT{i}" for i in range(1, 10))}:
        s = "_" + s  # nomes reservados do Windows
    return s


def pasta(pid: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", pid) or ".." in pid:
        raise ValueError("Identificador de projeto inválido.")
    p = config.PASTA_PROJETOS / pid
    if not p.is_dir():
        raise FileNotFoundError("Projeto não encontrado.")
    return p


def criar(nome_arquivo: str, dados: bytes) -> str:
    stem = _seguro(Path(nome_arquivo).stem)
    ext = Path(nome_arquivo).suffix.lower()
    pid = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}-{stem}"
    p = config.PASTA_PROJETOS / pid
    p.mkdir(parents=True, exist_ok=False)
    (p / f"original{ext}").write_bytes(dados)
    guardar(pid, "meta.json", {"nome": stem, "arquivo_original": f"original{ext}", "criado_em": time.time(),
                               "versao_formato": config.VERSAO_PROJETO})
    return pid


def original(pid: str) -> Path:
    p = pasta(pid)
    return p / ler(pid, "meta.json")["arquivo_original"]


def guardar(pid: str, nome: str, dados: Dict) -> None:
    p = config.PASTA_PROJETOS / pid
    (p / nome).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def ler(pid: str, nome: str, padrao=None):
    f = pasta(pid) / nome
    if not f.exists():
        return padrao
    return json.loads(f.read_text(encoding="utf-8"))


def arquivo(pid: str, nome: str) -> Path:
    if "/" in nome or "\\" in nome or ".." in nome:
        raise ValueError("Nome de arquivo inválido.")
    f = pasta(pid) / nome
    if not f.is_file():
        raise FileNotFoundError("Arquivo não encontrado.")
    return f


def arquivo_step(pid: str, nome_stl: str) -> Path:
    """Versão STEP (para o Fusion 360) de um STL do projeto. Gera na primeira vez e reaproveita enquanto o STL
    não mudar (se o modelo for gerado de novo, o STEP é refeito)."""
    import trimesh
    from ..mesh_generation.step import malha_para_step

    if not nome_stl.endswith(".stl"):
        raise ValueError("Só dá para converter arquivos .stl.")
    stl = arquivo(pid, nome_stl)
    destino = stl.with_suffix(".step")
    leve = stl.with_name(f"_leve_{stl.name}")  # cortador com inclinação em menos camadas (STEP leve)
    fonte = leve if leve.exists() and leve.stat().st_mtime >= stl.stat().st_mtime else stl
    if not destino.exists() or destino.stat().st_mtime < stl.stat().st_mtime:
        tmp = destino.with_suffix(".step.tmp")
        malha_para_step(trimesh.load(str(fonte), file_type="stl", force="mesh"), tmp, stl.stem)
        tmp.replace(destino)
    return destino


def imagem_canvas(pid: str, recorte_px: List[float]) -> str:
    """Recorta a imagem original exatamente na caixa da peça escolhida (imagem_canvas.png). No Fusion, ao
    calibrar o Canvas pela largura da imagem, ela cai em cima do modelo na medida certa. Devolve o nome ou ''."""
    from PIL import Image, ImageOps

    p = pasta(pid)
    destino = p / "imagem_canvas.png"
    if destino.exists():
        destino.unlink()
    orig = p / ler(pid, "meta.json")["arquivo_original"]
    if orig.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        return ""
    with Image.open(orig) as im:
        im = ImageOps.exif_transpose(im) if orig.suffix.lower() != ".png" else im
        x0, y0, x1, y1 = recorte_px
        caixa = (max(0, int(x0)), max(0, int(y0)), min(im.width, int(round(x1)) + 1), min(im.height, int(round(y1)) + 1))
        im.crop(caixa).save(destino)
    return destino.name


def pacote_zip(pid: str) -> Path:
    """Um arquivo só com tudo: STL (imprimir), STEP (Fusion), desenho em SVG, imagem para Canvas e instruções."""
    import zipfile

    p = pasta(pid)
    for nome in ("modelo.stl", "cortador.stl", "carimbo.stl"):
        if (p / nome).exists():
            arquivo_step(pid, nome)
    nomes_zip = {"modelo.stl": "para_imprimir/todas_as_pecas.stl", "cortador.stl": "para_imprimir/cortador.stl",
                 "carimbo.stl": "para_imprimir/carimbo.stl", "modelo.step": "para_o_fusion/todas_as_pecas.step",
                 "cortador.step": "para_o_fusion/cortador.step", "carimbo.step": "para_o_fusion/carimbo.step",
                 "desenho_fusion.svg": "para_o_fusion/desenho_na_medida.svg",
                 "imagem_canvas.png": "para_o_fusion/imagem_para_canvas.png"}
    if (p / "cortador.stl").exists() and (p / "carimbo.stl").exists():
        nomes_zip["modelo.stl"] = "para_imprimir/cortador_e_carimbo_juntos.stl"
        nomes_zip["modelo.step"] = "para_o_fusion/cortador_e_carimbo_juntos.step"
    projeto = ler(pid, "projeto.json") or {}
    largura = (projeto.get("resultado") or {}).get("desenho_mm", [None])[0]
    destino = p / "pacote.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dentro in nomes_zip.items():
            if (p / nome).exists():
                z.write(p / nome, dentro)
        z.writestr("LEIA-ME.txt", _leia_me_pacote(largura))
    return destino


def _leia_me_pacote(largura) -> str:
    medida = f"{largura:.1f} mm".replace(".", ",") if largura else "a largura do desenho"
    return f"""BISCUIT 3D STUDIO - SEUS ARQUIVOS

PASTA "para_imprimir" (.stl)
  Abra no fatiador (Bambu Studio, Cura...) e imprima.

PASTA "para_o_fusion" (.step, .svg, .png)
  carimbo.step / cortador.step: abra no Fusion 360 (Arquivo > Abrir > Abrir do meu computador).
  Eles abrem como corpo sólido, prontos para editar.

  Para desenhar as marcações por cima do carimbo, use UM destes:

  1) desenho_na_medida.svg  (mais fácil, já vem no tamanho certo)
     - Clique em "Criar esboço" e escolha a face de cima do carimbo.
     - Inserir > Inserir SVG > escolha o arquivo.
     - As linhas entram no tamanho exato. Se não caírem em cima do carimbo, arraste
       até a linha preta (contorno) ficar sobre a borda do carimbo.
     - Linhas vermelhas = detalhes do desenho (olhos, boca...). Use para extrudar.

  2) imagem_para_canvas.png  (a foto original, recortada na peça)
     - Inserir > Canvas > escolha a face de cima do carimbo e o arquivo.
     - No navegador, em Canvases: botão direito na imagem > Calibrar.
       Clique na borda esquerda e na borda direita da imagem e digite: {medida}
     - A imagem fica exatamente do tamanho do carimbo.
"""


def listar() -> List[Dict]:
    out = []
    for p in sorted(config.PASTA_PROJETOS.iterdir(), reverse=True):
        m = p / "meta.json"
        if p.is_dir() and m.exists():
            meta = json.loads(m.read_text(encoding="utf-8"))
            out.append({"id": p.name, "nome": meta.get("nome", p.name), "criado_em": meta.get("criado_em"),
                        "tem_modelo": (p / "modelo.stl").exists()})
    return out


def exportar(pid: str, destino: Path, nome_base: str) -> List[str]:
    """Copia os arquivos do projeto para a pasta escolhida SEM sobrescrever nada."""
    p = pasta(pid)
    destino = Path(destino).expanduser()
    destino.mkdir(parents=True, exist_ok=True)
    n, pasta_final = 1, destino / _seguro(nome_base)
    while pasta_final.exists():
        n += 1
        pasta_final = destino / f"{_seguro(nome_base)}-{n}"
    pasta_final.mkdir()
    copiados = []
    # o carimbo sempre vai também em STEP (para editar no Fusion 360)
    if (p / "carimbo.stl").exists():
        arquivo_step(pid, "carimbo.stl")
    for nome in ("modelo.stl", "cortador.stl", "carimbo.stl", "modelo.step", "cortador.step", "carimbo.step",
                 "vetor.svg", "desenho_fusion.svg", "imagem_canvas.png", "perfil.json", "projeto.json", "preview.png"):
        stl_irmao = p / nome.replace(".step", ".stl")
        if nome.endswith(".step") and (not stl_irmao.exists() or (p / nome).exists()
                                       and (p / nome).stat().st_mtime < stl_irmao.stat().st_mtime):
            continue  # STEP antigo, de um modelo que já foi refeito
        if (p / nome).exists():
            shutil.copy2(p / nome, pasta_final / nome)
            copiados.append(nome)
    orig = ler(pid, "meta.json")["arquivo_original"]
    shutil.copy2(p / orig, pasta_final / orig)
    copiados.append(orig)
    return [str(pasta_final)] + copiados
