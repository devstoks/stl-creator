"""Exporta uma malha fechada como STEP (sólido B-rep de faces planas), para abrir e editar no Fusion 360.

Por que STEP: o STL é só uma "casca" de triângulos; o Fusion abre STL como malha, que não dá para editar
direito. O STEP abre como **corpo sólido**: dá para criar esboço na face de cima e extrudar o desenho.

Como funciona: triângulos vizinhos no mesmo plano viram uma face só (a face de cima do carimbo vira uma única
face plana, com furos quando houver). Cada face é um plano limitado por segmentos de reta. Não usa nenhuma
biblioteca de CAD (mantém o executável leve); só numpy e trimesh, que o projeto já usa.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import trimesh


def _f(x: float) -> str:
    s = f"{x:.6f}".rstrip("0")
    s = s if not s.endswith(".") else s + "0"
    return "0.0" if s in ("-0.0", "-0.") else s


def _pt(p) -> str:
    return "(" + ",".join(_f(v) for v in p) + ")"


def _laços(faces: np.ndarray) -> List[List[int]]:
    """Arestas de borda (orientadas) de um grupo de triângulos, encadeadas em laços fechados."""
    dirigidas = set()
    for a, b, c in faces:
        dirigidas.update(((a, b), (b, c), (c, a)))
    borda = [e for e in dirigidas if (e[1], e[0]) not in dirigidas]
    saindo: Dict[int, List[int]] = {}
    for a, b in borda:
        saindo.setdefault(a, []).append(b)
    laços = []
    while saindo:
        inicio = next(iter(saindo))
        laço, atual = [inicio], inicio
        while True:
            prox = saindo[atual].pop()
            if not saindo[atual]:
                del saindo[atual]
            if prox == inicio:
                break
            laço.append(prox)
            atual = prox
            if atual not in saindo:  # malha aberta: não deveria acontecer com malha fechada
                raise ValueError("A malha não é fechada; não dá para gerar o STEP.")
        laços.append(laço)
    return laços


def _area_no_plano(pts: np.ndarray, normal: np.ndarray) -> float:
    # área com sinal do polígono 3D, medida ao longo da normal
    s = np.zeros(3)
    for i in range(len(pts)):
        s += np.cross(pts[i], pts[(i + 1) % len(pts)])
    return float(np.dot(s, normal)) / 2


def _limpar_colineares(laço: List[int], v: np.ndarray, fixos: set) -> List[int]:
    """Tira vértices no meio de uma reta, desde que não sejam usados por outras faces (fixos)."""
    if len(laço) <= 3:
        return laço
    out = []
    n = len(laço)
    for i in range(n):
        a, b, c = v[laço[i - 1]], v[laço[i]], v[laço[(i + 1) % n]]
        if laço[i] not in fixos:
            d1, d2 = b - a, c - b
            if np.linalg.norm(np.cross(d1, d2)) <= 1e-9 * (np.linalg.norm(d1) * np.linalg.norm(d2) + 1e-30) and np.dot(d1, d2) > 0:
                continue
        out.append(laço[i])
    return out if len(out) >= 3 else laço


class _Escritor:
    def __init__(self):
        self.linhas: List[str] = []
        self.n = 0

    def add(self, txt: str) -> int:
        self.n += 1
        self.linhas.append(f"#{self.n}={txt};")
        return self.n


def malha_para_step(malha: trimesh.Trimesh, caminho: Path, nome: str = "peca") -> Dict:
    """Grava `caminho` (.step). Retorna {'solidos', 'faces'}. Unidade: milímetro."""
    m = malha.copy()
    m.merge_vertices()
    corpos = [c for c in m.split(only_watertight=False)] or [m]

    w = _Escritor()
    ctx_app = w.add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    w.add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{ctx_app})")
    ctx_prod = w.add(f"PRODUCT_CONTEXT('',#{ctx_app},'mechanical')")
    ctx_def = w.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{ctx_app},'design')")
    prod = w.add(f"PRODUCT('{nome}','{nome}','',(#{ctx_prod}))")
    w.add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{prod}))")
    form = w.add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdef = w.add(f"PRODUCT_DEFINITION('design','',#{form},#{ctx_def})")
    pshape = w.add(f"PRODUCT_DEFINITION_SHAPE('','',#{pdef})")
    u_len = w.add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    u_ang = w.add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    u_sol = w.add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    inc = w.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-06),#{u_len},'distance_accuracy_value','confusion accuracy')")
    ctx_geo = w.add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{inc}))"
                    f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{u_len},#{u_ang},#{u_sol}))REPRESENTATION_CONTEXT('Context3D','3D Context'))")
    o = w.add("CARTESIAN_POINT('',(0.0,0.0,0.0))")
    dz = w.add("DIRECTION('',(0.0,0.0,1.0))")
    dx = w.add("DIRECTION('',(1.0,0.0,0.0))")
    eixo_global = w.add(f"AXIS2_PLACEMENT_3D('',#{o},#{dz},#{dx})")

    solidos, total_faces = [], 0
    for k, corpo in enumerate(corpos):
        v = np.asarray(corpo.vertices, dtype=float)
        tri = np.asarray(corpo.faces)
        normais = np.asarray(corpo.face_normals)
        # grupos de triângulos coplanares e vizinhos (facets) + triângulos soltos
        grupos = [list(g) for g in corpo.facets]
        usados = set(i for g in grupos for i in g)
        grupos += [[i] for i in range(len(tri)) if i not in usados]

        laços_por_face = []
        for g in grupos:
            n = normais[g].mean(axis=0)
            n /= np.linalg.norm(n)
            laços_por_face.append((n, _laços(tri[g])))

        # vértice "fixo" = aparece em laços de 3+ faces (canto de verdade); os demais são só pontos numa reta
        cont: Dict[int, int] = {}
        for _, ls in laços_por_face:
            for laço in ls:
                for i in set(laço):
                    cont[i] = cont.get(i, 0) + 1
        fixos = {i for i, c in cont.items() if c >= 3}

        pts_id: Dict[int, int] = {}
        vtx_id: Dict[int, int] = {}
        arestas: Dict[Tuple[int, int], int] = {}

        def vertice(i: int) -> int:
            if i not in vtx_id:
                pts_id[i] = w.add(f"CARTESIAN_POINT('',{_pt(v[i])})")
                vtx_id[i] = w.add(f"VERTEX_POINT('',#{pts_id[i]})")
            return vtx_id[i]

        def aresta(a: int, b: int) -> str:
            chave = (a, b) if a < b else (b, a)
            if chave not in arestas:
                p, q = chave
                va, vb = vertice(p), vertice(q)
                d = v[q] - v[p]
                comp = float(np.linalg.norm(d))
                dd = w.add(f"DIRECTION('',{_pt(d / comp)})")
                vec = w.add(f"VECTOR('',#{dd},{_f(comp)})")
                linha = w.add(f"LINE('',#{pts_id[p]},#{vec})")
                arestas[chave] = w.add(f"EDGE_CURVE('',#{va},#{vb},#{linha},.T.)")
            return f"ORIENTED_EDGE('',*,*,#{arestas[chave]},{'.T.' if (a, b) == chave else '.F.'})"

        faces_ids = []
        for n, ls in laços_por_face:
            ls = [_limpar_colineares(l, v, fixos) for l in ls]
            areas = [_area_no_plano(v[l], n) for l in ls]
            externo = int(np.argmax(areas))
            limites = []
            for j, l in enumerate(ls):
                oe = [w.add(aresta(l[i], l[(i + 1) % len(l)])) for i in range(len(l))]
                loop = w.add("EDGE_LOOP('',(" + ",".join(f"#{x}" for x in oe) + "))")
                tipo = "FACE_OUTER_BOUND" if j == externo else "FACE_BOUND"
                limites.append(w.add(f"{tipo}('',#{loop},.T.)"))
            orig = v[ls[externo][0]]
            ref = np.cross(n, [0, 0, 1.0]) if abs(n[2]) < 0.9 else np.cross(n, [1.0, 0, 0])
            ref /= np.linalg.norm(ref)
            po = w.add(f"CARTESIAN_POINT('',{_pt(orig)})")
            pn = w.add(f"DIRECTION('',{_pt(n)})")
            pr = w.add(f"DIRECTION('',{_pt(ref)})")
            ax = w.add(f"AXIS2_PLACEMENT_3D('',#{po},#{pn},#{pr})")
            plano = w.add(f"PLANE('',#{ax})")
            faces_ids.append(w.add("ADVANCED_FACE('',(" + ",".join(f"#{x}" for x in limites) + f"),#{plano},.T.)"))
        casca = w.add("CLOSED_SHELL('',(" + ",".join(f"#{x}" for x in faces_ids) + "))")
        solidos.append(w.add(f"MANIFOLD_SOLID_BREP('{nome}_{k + 1}',#{casca})"))
        total_faces += len(faces_ids)

    rep = w.add("ADVANCED_BREP_SHAPE_REPRESENTATION('',(" + ",".join(f"#{x}" for x in solidos) + f",#{eixo_global}),#{ctx_geo})")
    w.add(f"SHAPE_DEFINITION_REPRESENTATION(#{pshape},#{rep})")

    agora = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    cab = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('Biscuit 3D Studio'),'2;1');",
           f"FILE_NAME('{Path(caminho).name}','{agora}',(''),(''),'Biscuit 3D Studio','Biscuit 3D Studio','');",
           "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));", "ENDSEC;", "DATA;"]
    Path(caminho).write_text("\n".join(cab + w.linhas + ["ENDSEC;", "END-ISO-10303-21;", ""]), encoding="ascii")
    return {"solidos": len(solidos), "faces": total_faces}
