"""Relevo automático do carimbo.

O relevo de um carimbo é feito dos DETALHES de dentro do desenho (olhos, boca, linhas da concha…).
Esses detalhes quase nunca são contornos separados na vetorização (são só cor dentro da peça), então
aqui eles são extraídos direto da imagem original:

  * linhas: fronteiras entre cores / tons (bordas internas do desenho);
  * partes escuras: olhos, boca, contornos pretos.

Tudo é calculado numa imagem de trabalho em ~12 px/mm, já na espessura final de impressão, e devolvido
em coordenadas da imagem original (pixels), prontas para entrar no mesmo caminho dos contornos manuais.
"""
import io
from typing import Dict, List, Literal, Optional

import cv2
import numpy as np
from PIL import Image
from pydantic import BaseModel, Field
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

PX_POR_MM_TRABALHO = 12.0
LADO_MAX_TRABALHO = 1800  # px, para não pesar em desenhos grandes


class ParamsRelevo(BaseModel):
    ativo: bool = True
    modo: Literal["ambos", "linhas", "escuras"] = "ambos"
    detalhe: int = Field(5, ge=1, le=10, description="1 = poucos detalhes, 10 = muitos.")
    linha_mm: Optional[float] = Field(None, ge=0.3, le=5, description="Espessura das linhas; vazio = mínimo do perfil + folga.")
    margem_borda_mm: float = Field(0.5, ge=0, le=5, description="Distância mínima entre o relevo e a borda do desenho.")


def _poligono_para_mascara(g: BaseGeometry, forma, x0: float, y0: float, f: float) -> np.ndarray:
    m = np.zeros(forma, np.uint8)

    def pts(coords):
        return np.round((np.asarray(coords) - [x0, y0]) * f).astype(np.int32)

    polys = [g] if isinstance(g, Polygon) else list(getattr(g, "geoms", []))
    for p in polys:
        if p.is_empty:
            continue
        cv2.fillPoly(m, [pts(p.exterior.coords)], 255)
        for r in p.interiors:
            cv2.fillPoly(m, [pts(r.coords)], 0)
    return m


def _elipse(diametro_px: float) -> np.ndarray:
    d = max(1, int(round(diametro_px)))
    if d % 2 == 0:
        d += 1
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))


def _regioes_de_cor(rgb_t: np.ndarray, interior: np.ndarray, detalhe: int, s: float):
    """Agrupa os pixels em regiões de cor bem distintas.
    Retorna (rótulos HxW, centros Lab (K,3)). Cores parecidas (sombreado suave) viram a mesma região,
    então só sobram as fronteiras que um olho humano percebe como 'linha' do desenho."""
    suave = cv2.GaussianBlur(rgb_t, (0, 0), max(0.5, 0.12 * s))
    lab = cv2.cvtColor(suave.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)  # L 0..100, a/b ~ -127..127
    h, w = lab.shape[:2]
    pix = lab[interior > 0].reshape(-1, 3)
    if len(pix) < 50:
        return None, None
    rng = np.random.default_rng(7)  # reprodutível: mesma imagem -> mesmo relevo
    amostra = pix if len(pix) <= 30000 else pix[rng.choice(len(pix), 30000, replace=False)]
    k = int(np.interp(detalhe, [1, 10], [5, 14]))
    k = max(2, min(k, len(amostra) // 10))
    cv2.setRNGSeed(7)
    _, _, centros = cv2.kmeans(amostra.astype(np.float32), k, None,
                               (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    # junta centros parecidos (diferença de cor menor que o limite)
    limite = float(np.interp(detalhe, [1, 10], [30, 13]))
    centros = [c for c in centros]
    mudou = True
    while mudou and len(centros) > 1:
        mudou = False
        for i in range(len(centros)):
            for j in range(i + 1, len(centros)):
                if np.linalg.norm(centros[i] - centros[j]) < limite:
                    centros[i] = (centros[i] + centros[j]) / 2
                    del centros[j]
                    mudou = True
                    break
            if mudou:
                break
    cent = np.array(centros, np.float32)
    dist = np.linalg.norm(lab[:, :, None, :] - cent[None, None, :, :], axis=3)
    rot = np.argmin(dist, axis=2).astype(np.uint8)
    # tira o serrilhado e as manchas minúsculas
    rot = cv2.medianBlur(rot, 2 * int(max(1, round(0.2 * s))) + 1)
    return rot, cent


def _remover_regioes_pequenas(rot: np.ndarray, area_min_px: float) -> np.ndarray:
    """Regiões menores que o mínimo imprimível passam para a cor vizinha mais comum."""
    out = rot.copy()
    for lab_id in np.unique(rot):
        n, comp, est, _ = cv2.connectedComponentsWithStats((out == lab_id).astype(np.uint8), connectivity=4)
        for i in range(1, n):
            if est[i, cv2.CC_STAT_AREA] < area_min_px:
                m = (comp == i).astype(np.uint8)
                anel = cv2.dilate(m, np.ones((3, 3), np.uint8)) - m
                viz = out[anel > 0]
                viz = viz[viz != lab_id]
                if viz.size:
                    out[m > 0] = np.bincount(viz).argmax()
    return out


def calcular_relevo(imagem: bytes, forma_px: BaseGeometry, px_por_mm: float, p: ParamsRelevo,
                    linha_minima_mm: float, distancia_minima_mm: float) -> Dict:
    """Retorna {"geometria": shapely em px da imagem original, "n_pecas": int, "area_mm2": float}."""
    vazio = {"geometria": Polygon(), "n_pecas": 0, "area_mm2": 0.0}
    if forma_px is None or forma_px.is_empty or px_por_mm <= 0:
        return vazio
    im = Image.open(io.BytesIO(imagem))
    im.load()
    rgba = np.array(im.convert("RGBA"))
    H, W = rgba.shape[:2]
    X0, Y0, X1, Y1 = forma_px.bounds
    pad = 3
    cx0, cy0 = max(0, int(np.floor(X0)) - pad), max(0, int(np.floor(Y0)) - pad)
    cx1, cy1 = min(W, int(np.ceil(X1)) + pad), min(H, int(np.ceil(Y1)) + pad)
    if cx1 - cx0 < 4 or cy1 - cy0 < 4:
        return vazio
    rgb = rgba[cy0:cy1, cx0:cx1, :3]

    # imagem de trabalho: ~12 px por mm do desenho final
    s = PX_POR_MM_TRABALHO
    f = s / px_por_mm
    f = min(f, LADO_MAX_TRABALHO / max(rgb.shape[:2]))
    s = f * px_por_mm  # px de trabalho por mm (pode ter caído pelo limite)
    interp = cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC
    rgb_t = cv2.resize(rgb, None, fx=f, fy=f, interpolation=interp)
    h, w = rgb_t.shape[:2]

    mascara = _poligono_para_mascara(forma_px, (h, w), cx0, cy0, f)
    interior = cv2.erode(mascara, _elipse(2 * p.margem_borda_mm * s)) if p.margem_borda_mm > 0 else mascara
    if not interior.any():
        return vazio

    largura_mm = max(p.linha_mm or 0.0, linha_minima_mm + 0.1)
    rot, cent = _regioes_de_cor(rgb_t, interior, p.detalhe, s)
    if rot is None:
        return vazio
    rot = _remover_regioes_pequenas(rot, 0.8 * s * s)

    linhas = np.zeros((h, w), np.uint8)
    if p.modo in ("ambos", "linhas"):
        # fronteira entre regiões de cor diferentes, engrossada até a espessura de impressão
        dif = np.zeros((h, w), bool)
        dif[:, :-1] |= rot[:, :-1] != rot[:, 1:]
        dif[:-1, :] |= rot[:-1, :] != rot[1:, :]
        linhas = cv2.dilate(dif.astype(np.uint8) * 255, _elipse(largura_mm * s))

    escuras = np.zeros((h, w), np.uint8)
    if p.modo in ("ambos", "escuras"):
        lim_l = float(np.interp(p.detalhe, [1, 10], [28, 45]))  # L (0..100) abaixo do qual é "escuro"
        # 1) regiões escuras inteiras (olhos, miolo da espiral…)
        for i, c in enumerate(cent):
            if c[0] < lim_l:
                escuras[rot == i] = 255
        # 2) traços escuros finos (sorriso, narinas…): somem na etapa de regiões, então são achados por pixel
        lab_f = cv2.cvtColor(cv2.GaussianBlur(rgb_t, (0, 0), max(0.5, 0.08 * s)).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
        escuro_pix = ((lab_f[..., 0] < lim_l) & (interior > 0)).astype(np.uint8) * 255
        grosso = cv2.morphologyEx(escuro_pix, cv2.MORPH_OPEN, _elipse(largura_mm * s))
        fino = cv2.bitwise_and(escuro_pix, cv2.bitwise_not(grosso))
        n_f, rot_f, est_f, _ = cv2.connectedComponentsWithStats((fino > 0).astype(np.uint8), connectivity=8)
        fino_ok = np.zeros_like(fino)
        for i in range(1, n_f):  # só traços com comprimento aproximado de pelo menos 1,2 mm
            if max(est_f[i, cv2.CC_STAT_WIDTH], est_f[i, cv2.CC_STAT_HEIGHT]) >= 1.2 * s:
                fino_ok[rot_f == i] = 255
        escuras = cv2.bitwise_or(escuras, cv2.bitwise_or(grosso, cv2.dilate(fino_ok, _elipse(largura_mm * s))))

    rel = cv2.bitwise_or(linhas, escuras)
    # une elementos mais próximos que o mínimo (senão grudariam na impressão) e tira farpas finas
    rel = cv2.morphologyEx(rel, cv2.MORPH_CLOSE, _elipse(distancia_minima_mm * s))
    rel = cv2.bitwise_and(rel, interior)
    rel = cv2.morphologyEx(rel, cv2.MORPH_OPEN, _elipse(0.8 * largura_mm * s))

    # descarta ilhas pequenas demais para imprimir
    area_min_px = max(1.0, 1.2 * largura_mm) * s * s
    n, rot, est, _ = cv2.connectedComponentsWithStats((rel > 0).astype(np.uint8), connectivity=8)
    limpo = np.zeros_like(rel)
    for i in range(1, n):
        if est[i, cv2.CC_STAT_AREA] >= area_min_px:
            limpo[rot == i] = 255
    if not limpo.any():
        return vazio

    cs, hier = cv2.findContours(limpo, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    eps = 0.04 * s
    pecas: List[Polygon] = []
    for i, c in enumerate(cs):
        if hier[0][i][3] != -1 or len(c) < 3:  # só contornos externos; furos entram abaixo
            continue
        ext = cv2.approxPolyDP(c, eps, True)[:, 0, :].astype(float)
        furos = []
        j = hier[0][i][2]
        while j != -1:
            if len(cs[j]) >= 3:
                fr = cv2.approxPolyDP(cs[j], eps, True)[:, 0, :].astype(float)
                if len(fr) >= 3:
                    furos.append(fr)
            j = hier[0][j][0]
        if len(ext) < 3:
            continue
        pol = Polygon(ext, furos)
        if not pol.is_valid:
            pol = pol.buffer(0)
        if not pol.is_empty:
            pecas.append(pol)
    if not pecas:
        return vazio
    g = unary_union(pecas)
    # volta para as coordenadas da imagem original
    from shapely import affinity
    g = affinity.scale(g, 1 / f, 1 / f, origin=(0, 0))
    g = affinity.translate(g, cx0, cy0)
    n_pecas = len(getattr(g, "geoms", [g]))
    return {"geometria": g, "n_pecas": n_pecas, "area_mm2": float(g.area / (px_por_mm ** 2))}


def para_json(g: BaseGeometry) -> List[Dict]:
    """Polígonos (com furos) em px da imagem, para a prévia na interface."""
    polys = [g] if isinstance(g, Polygon) else list(getattr(g, "geoms", []))
    out = []
    for p in polys:
        if p.is_empty:
            continue
        out.append({"pontos": np.round(np.asarray(p.exterior.coords), 1).tolist(),
                    "buracos": [np.round(np.asarray(r.coords), 1).tolist() for r in p.interiors]})
    return out
