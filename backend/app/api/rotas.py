"""Endpoints da API local (documentação automática em /docs)."""
import json
import logging
import time
from pathlib import Path
from typing import List

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..core import config
from ..models.perfil import PARAMETROS_META, PerfilFabricacao
from ..models.schemas import (ExportarRequisicao, GerarRequisicao, RelevoPreviaRequisicao, SalvarProjetoRequisicao,
                              VetorizarRequisicao)
from ..services.mesh_generation.geracao import ErroGeracao, gerar
from ..services.profiles import repositorio as perfis
from ..services.projects import repositorio as projetos
from ..services.geometry_2d import formas as f2d
from ..services.vectorization import contornos as vet
from ..services.vectorization import relevo as rel_auto

log = logging.getLogger("b3d")
router = APIRouter(prefix="/api")


def _erro(e: Exception):
    if isinstance(e, FileNotFoundError):
        raise HTTPException(404, str(e))
    if isinstance(e, PermissionError):
        raise HTTPException(403, str(e))
    if isinstance(e, (ValueError, ErroGeracao)):
        raise HTTPException(400, str(e))
    log.exception("Erro inesperado")
    raise HTTPException(500, "Erro inesperado. Veja o log em " + str(config.PASTA_LOGS))


@router.get("/health")
def health():
    import cv2, manifold3d, shapely, trimesh  # noqa
    from ..versao import VERSAO
    return {"ok": True, "versao": VERSAO, "pasta_dados": str(config.PASTA_DADOS),
            "versao_formato_projeto": config.VERSAO_PROJETO,
            "dependencias": {"opencv": cv2.__version__, "shapely": shapely.__version__, "trimesh": trimesh.__version__,
                             "manifold3d": "ok"}}


# ---------------- Preferências e janela ----------------
@router.get("/preferences")
def ler_preferencias():
    from ..services import preferencias
    return preferencias.ler()


@router.put("/preferences")
def guardar_preferencias(dados: dict):
    from ..services import preferencias
    return preferencias.guardar(dados)


@router.post("/janela/focar")
def focar_janela():
    from ..services import janela
    return {"ok": janela.focar()}


# ---------------- Atualização automática ----------------
@router.get("/update/check")
def verificar_atualizacao():
    from ..services import atualizacao
    return atualizacao.verificar()


@router.post("/update/apply")
def aplicar_atualizacao():
    from ..services import atualizacao
    try:
        return atualizacao.iniciar()
    except Exception as e:
        _erro(e)


@router.get("/update/status")
def estado_atualizacao():
    from ..services import atualizacao
    return atualizacao.estado()


# ---------------- Perfis ----------------
@router.get("/profiles")
def listar_perfis():
    return {"perfis": perfis.listar(), "parametros": PARAMETROS_META}


@router.get("/profiles/{pid}")
def ler_perfil(pid: str):
    try:
        return perfis.ler(pid).model_dump()
    except Exception as e:
        _erro(e)


@router.post("/profiles")
def criar_perfil(perfil: PerfilFabricacao):
    try:
        return {"id": perfis.criar(perfil)}
    except Exception as e:
        _erro(e)


@router.put("/profiles/{pid}")
def atualizar_perfil(pid: str, perfil: PerfilFabricacao):
    try:
        perfis.atualizar(pid, perfil)
        return {"ok": True}
    except Exception as e:
        _erro(e)


@router.delete("/profiles/{pid}")
def excluir_perfil(pid: str):
    try:
        perfis.excluir(pid)
        return {"ok": True}
    except Exception as e:
        _erro(e)


# ---------------- Importação / vetorização ----------------
@router.post("/import")
async def importar(arquivo: UploadFile = File(...)):
    ext = Path(arquivo.filename or "").suffix.lower()
    if ext not in config.EXTENSOES_IMAGEM | config.EXTENSOES_SVG:
        raise HTTPException(400, "Formato não suportado. Use PNG, JPG ou SVG.")
    dados = await arquivo.read(config.TAMANHO_MAX_UPLOAD + 1)
    if len(dados) > config.TAMANHO_MAX_UPLOAD:
        raise HTTPException(400, "Arquivo grande demais (máximo 25 MB).")
    try:
        if ext in config.EXTENSOES_SVG:
            r = vet.vetorizar_svg(dados)
        else:
            r = vet.vetorizar_raster(dados, vet.ParamsVetorizacao())
        pid = projetos.criar(arquivo.filename, dados)
        r["papeis"] = vet.papeis_padrao(r["contornos"], r.get("largura", 0), r.get("altura", 0))
        r["tipo_arquivo"] = "svg" if ext in config.EXTENSOES_SVG else "raster"
        projetos.guardar(pid, "vetor.json", r)
        return {"projeto_id": pid, **r}
    except Exception as e:
        _erro(e)


@router.get("/projects/{pid}/original")
def original(pid: str):
    try:
        return FileResponse(projetos.original(pid))
    except Exception as e:
        _erro(e)


@router.post("/projects/{pid}/vectorize")
def revetorizar(pid: str, req: VetorizarRequisicao):
    try:
        orig = projetos.original(pid)
        if orig.suffix.lower() == ".svg":
            raise ValueError("SVG já é vetorial: não precisa vetorizar de novo.")
        r = vet.vetorizar_raster(orig.read_bytes(), req.params)
        r["papeis"] = vet.papeis_padrao(r["contornos"], r.get("largura", 0), r.get("altura", 0))
        r["tipo_arquivo"] = "raster"
        projetos.guardar(pid, "vetor.json", r)
        return r
    except Exception as e:
        _erro(e)


# ---------------- Relevo automático ----------------
def _calcular_relevo_auto(pid: str, contornos, papeis, largura_mm: float, params, perfil):
    """Relevo automático a partir da imagem original. Vazio para SVG (não há imagem para ler)."""
    orig = projetos.original(pid)
    if orig.suffix.lower() == ".svg":
        raise ValueError("O relevo automático precisa de uma imagem (PNG/JPG). Em SVG, marque os relevos à mão.")
    polys = {c["id"]: f2d.poligono_de_pontos(c["pontos"]) for c in contornos}
    externos = [polys[i] for i, pp in papeis.items() if pp == "externo" and i in polys and not polys[i].is_empty]
    if not externos:
        raise ValueError("Escolha uma peça como Forma do cortador para calcular o relevo.")
    forma = f2d.uniao_externa(externos)
    x0, _, x1, _ = forma.bounds
    if x1 - x0 <= 0:
        raise ValueError("A forma escolhida tem largura zero.")
    return rel_auto.calcular_relevo(orig.read_bytes(), forma, (x1 - x0) / largura_mm, params,
                                    perfil.espessura_minima_linha_mm, perfil.distancia_minima_elementos_mm)


@router.post("/projects/{pid}/relief")
def previa_relevo(pid: str, req: RelevoPreviaRequisicao):
    try:
        vetor = projetos.ler(pid, "vetor.json")
        r = _calcular_relevo_auto(pid, vetor["contornos"], req.papeis, req.largura_mm, req.params, req.perfil)
        return {"poligonos": rel_auto.para_json(r["geometria"]), "n_pecas": r["n_pecas"],
                "area_mm2": round(r["area_mm2"], 1)}
    except Exception as e:
        _erro(e)


# ---------------- Geração / projeto ----------------
@router.post("/projects/{pid}/generate")
def gerar_modelo(pid: str, req: GerarRequisicao):
    try:
        pasta = projetos.pasta(pid)
        vetor = projetos.ler(pid, "vetor.json")
        t0 = time.time()
        extra, info_relevo = None, None
        if req.tipo == "conjunto" and req.relevo_auto.ativo and not req.carimbo_liso:
            ra = _calcular_relevo_auto(pid, vetor["contornos"], req.papeis, req.largura_mm, req.relevo_auto, req.perfil)
            extra, info_relevo = ra["geometria"], {"n_pecas": ra["n_pecas"], "area_mm2": round(ra["area_mm2"], 1)}
        r = gerar(pasta, vetor["contornos"], req.papeis, req.tipo, req.perfil, req.largura_mm,
                  req.altura_mm, req.manter_proporcao, relevo_extra_px=extra, carimbo_liso=req.carimbo_liso)
        if req.tipo == "conjunto" and req.carimbo_liso:
            r["carimbo_liso"] = True
        if info_relevo is not None:
            r["relevo_auto"] = info_relevo
            if info_relevo["n_pecas"] == 0 and not any(v == "detalhe" for v in req.papeis.values()):
                r["avisos"].append("Não encontrei detalhes para levantar no carimbo: ele ficou liso. "
                                   "Aumente a 'quantidade de detalhes' ou marque relevos à mão.")
                if r["status"] == "APROVADO":
                    r["status"] = "ATENCAO"
        if r.get("recorte_px"):
            try:
                r["imagem_canvas"] = projetos.imagem_canvas(pid, r["recorte_px"]) or None
            except Exception:  # imagem auxiliar: nunca impede o modelo de sair
                log.exception("Falha ao recortar a imagem para o Canvas")
        if (pasta / "desenho_fusion.svg").exists():
            r["desenho_fusion"] = "desenho_fusion.svg"
        r["tempo_s"] = round(time.time() - t0, 2)
        (pasta / "perfil.json").write_text(json.dumps(req.perfil.model_dump(), indent=2, ensure_ascii=False), "utf-8")
        projetos.guardar(pid, "projeto.json", {"versao_formato": config.VERSAO_PROJETO, "requisicao": req.model_dump(),
                                               "resultado": r})
        return r
    except Exception as e:
        _erro(e)


@router.get("/projects/{pid}/files/{nome}")
def baixar_arquivo(pid: str, nome: str):
    try:
        return FileResponse(projetos.arquivo(pid, nome))
    except Exception as e:
        _erro(e)


@router.get("/projects/{pid}/step/{nome}")
def baixar_step(pid: str, nome: str):
    """Converte o STL indicado (ex.: carimbo.stl) em STEP, para abrir como corpo sólido no Fusion 360."""
    try:
        f = projetos.arquivo_step(pid, nome)
        return FileResponse(f, filename=f.name, media_type="application/step")
    except Exception as e:
        _erro(e)


@router.get("/projects/{pid}/pacote")
def baixar_pacote(pid: str):
    """Tudo num arquivo só (.zip): STL para imprimir + STEP, SVG e imagem para o Fusion 360."""
    try:
        f = projetos.pacote_zip(pid)
        nome = projetos.ler(pid, "meta.json").get("nome", "biscuit")
        return FileResponse(f, filename=f"{nome}-arquivos.zip", media_type="application/zip")
    except Exception as e:
        _erro(e)


@router.get("/projects")
def listar_projetos():
    return {"projetos": projetos.listar()}


@router.get("/projects/{pid}")
def abrir_projeto(pid: str):
    try:
        return {"id": pid, "meta": projetos.ler(pid, "meta.json"), "vetor": projetos.ler(pid, "vetor.json"),
                "projeto": projetos.ler(pid, "projeto.json"), "estado_ui": projetos.ler(pid, "estado_ui.json")}
    except Exception as e:
        _erro(e)


@router.post("/projects/{pid}")
def salvar_projeto(pid: str, req: SalvarProjetoRequisicao):
    try:
        projetos.pasta(pid)
        projetos.guardar(pid, "estado_ui.json", req.estado)
        return {"ok": True}
    except Exception as e:
        _erro(e)


@router.post("/projects/{pid}/export")
def exportar(pid: str, req: ExportarRequisicao):
    try:
        destino = Path(req.pasta_destino) if req.pasta_destino else config.PASTA_EXPORTACOES
        nome = req.nome or projetos.ler(pid, "meta.json")["nome"]
        itens = projetos.exportar(pid, destino, nome)
        return {"pasta": itens[0], "arquivos": itens[1:]}
    except Exception as e:
        _erro(e)
