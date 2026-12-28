"""Validação do STL gerado: reabre o arquivo exportado e verifica integridade e dimensões.

Estados: APROVADO (nada detectado), ATENCAO (revisar), BLOQUEADO (não exportar com segurança).
Isto NÃO garante impressão perfeita: a aprovação digital não substitui a impressão de teste.
"""
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import trimesh


def validar_stl(
    caminho: Path,
    extensao_esperada_xy: Optional[List[float]] = None,
    componentes_esperados: Optional[int] = None,
    avisos_extra: Optional[List[str]] = None,
    tol_mm: float = 0.5,
) -> Dict:
    avisos: List[str] = list(avisos_extra or [])
    erros: List[str] = []
    r: Dict = {"arquivo": caminho.name}

    if not caminho.exists() or caminho.stat().st_size < 84:
        erros.append("O arquivo STL não foi gerado ou está vazio.")
        return _fecha(r, avisos, erros)
    r["tamanho_bytes"] = caminho.stat().st_size

    try:
        t = trimesh.load(str(caminho), file_type="stl", force="mesh", process=True)
    except Exception as e:  # leitor de malha não conseguiu abrir
        erros.append(f"O STL gerado não pôde ser reaberto: {e}")
        return _fecha(r, avisos, erros)

    if len(t.faces) == 0:
        erros.append("A malha não tem faces.")
        return _fecha(r, avisos, erros)

    r["faces"] = int(len(t.faces))
    r["extensao_mm"] = [round(float(v), 3) for v in t.extents]
    r["unidade"] = "mm"
    if not np.isfinite(t.vertices).all():
        erros.append("Há coordenadas inválidas (NaN/infinito) na malha.")
    if (t.extents <= 0).any():
        erros.append("Alguma dimensão X/Y/Z não é positiva.")

    degenerada = int((t.area_faces < 1e-7).sum())
    r["faces_degeneradas"] = degenerada
    if degenerada > max(5, 0.001 * len(t.faces)):  # poucas faces de área ~0 são inofensivas (junções em T)
        avisos.append(f"{degenerada} face(s) degenerada(s) detectada(s).")

    r["watertight"] = bool(t.is_watertight)
    r["orientacao_consistente"] = bool(t.is_winding_consistent)
    if not t.is_watertight:
        erros.append("A malha não é fechada (watertight); o fatiador pode falhar.")
    if not t.is_winding_consistent:
        avisos.append("A orientação das faces é inconsistente.")

    vol = float(t.volume) if t.is_watertight else float("nan")
    r["volume_mm3"] = round(vol, 2) if np.isfinite(vol) else None
    if np.isfinite(vol) and vol <= 0:
        erros.append("O volume da malha não é positivo.")

    comp = len(t.split(only_watertight=False))
    r["componentes"] = comp
    if componentes_esperados is not None and comp != componentes_esperados:
        avisos.append(f"Esperava {componentes_esperados} peça(s) separada(s), mas há {comp}.")

    if t.is_watertight:
        soltas, z_sem_apoio = _sem_apoio(t)
        r["pecas_soltas"] = soltas
        if soltas:
            erros.append(f"{soltas} pedaço(s) do modelo começa(m) no ar, sem tocar a mesa da impressora.")
        if z_sem_apoio is not None:
            r["sem_apoio_z_mm"] = z_sem_apoio
            erros.append(f"Há partes sem apoio por baixo (a partir de {z_sem_apoio:.1f} mm de altura): "
                         "ficariam penduradas no ar e a impressão falharia.")

    if extensao_esperada_xy:
        ex, ey = t.extents[0], t.extents[1]
        dx, dy = abs(ex - extensao_esperada_xy[0]), abs(ey - extensao_esperada_xy[1])
        r["extensao_esperada_mm"] = [round(v, 3) for v in extensao_esperada_xy]
        if dx > tol_mm or dy > tol_mm:
            avisos.append(
                f"As dimensões do STL ({ex:.2f} × {ey:.2f} mm) diferem do esperado "
                f"({extensao_esperada_xy[0]:.2f} × {extensao_esperada_xy[1]:.2f} mm)."
            )
    return _fecha(r, avisos, erros)


PASSO_APOIO_MM = 0.5       # distância entre as fatias comparadas
BALANCO_MAX_MM = 0.3       # quanto uma fatia pode avançar sobre a de baixo (inclinação de 5° avança 0,04 mm)
AREA_SEM_APOIO_MM2 = 0.5   # abaixo disso é ruído numérico
LINHA_IMPRIMIVEL_MM = 0.4  # o fatiador ignora o que é mais fino que isso (bico de 0,4 mm)


def _sem_apoio(t: trimesh.Trimesh):
    """(nº de pedaços que não tocam z mínimo, altura da 1ª parte sem apoio ou None).
    Compara fatias horizontais: o que a impressora vai de fato imprimir numa fatia (partes com pelo menos
    LINHA_IMPRIMIVEL_MM de largura) precisa ter material imprimível logo abaixo. Isso pega também paredes que
    afinam para baixo até sumir (como numa fenda estreita), onde a primeira linha impressa nasceria no ar."""
    from manifold3d import JoinType, Manifold, Mesh

    z_mesa = float(t.bounds[0][2])
    soltas = sum(1 for c in t.split(only_watertight=False) if c.bounds[0][2] > z_mesa + 0.05)
    m = Manifold(Mesh(vert_properties=np.asarray(t.vertices, dtype=np.float32),
                      tri_verts=np.asarray(t.faces, dtype=np.uint32)))
    if m.is_empty():
        return soltas, None
    zs = np.arange(z_mesa + PASSO_APOIO_MM / 2, float(t.bounds[1][2]) - 0.05, PASSO_APOIO_MM)
    abaixo = None
    meia = LINHA_IMPRIMIVEL_MM / 2
    for z in zs:
        fatia = m.slice(float(z)).offset(-meia, JoinType.Round, 2.0, 16).offset(meia, JoinType.Round, 2.0, 16)
        if abaixo is not None:
            falta = fatia - abaixo.offset(BALANCO_MAX_MM, JoinType.Round, 2.0, 16)
            if falta.area() > AREA_SEM_APOIO_MM2:
                return soltas, round(float(z), 2)
        abaixo = fatia
    return soltas, None


def _fecha(r: Dict, avisos: List[str], erros: List[str]) -> Dict:
    r["avisos"] = avisos
    r["erros"] = erros
    r["status"] = "BLOQUEADO" if erros else ("ATENCAO" if avisos else "APROVADO")
    return r
