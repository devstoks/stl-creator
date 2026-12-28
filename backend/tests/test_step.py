"""Exportação STEP (para editar no Fusion 360): sólido fechado, faces planas, mesmas medidas do STL."""
import re
from collections import Counter

from shapely.geometry import Point, Polygon

from app.models.perfil import perfil_padrao
from app.services.mesh_generation import construtor as c
from app.services.mesh_generation.step import malha_para_step
from test_relevo import _importar


def _checar_step(texto: str):
    assert texto.startswith("ISO-10303-21;") and texto.rstrip().endswith("END-ISO-10303-21;")
    assert "SI_UNIT(.MILLI.,.METRE.)" in texto
    # sólido fechado: cada aresta é usada por exatamente duas faces, uma em cada sentido
    arestas = set(re.findall(r"#(\d+)=EDGE_CURVE", texto))
    usos = Counter(re.findall(r"ORIENTED_EDGE\('',\*,\*,#(\d+),\.(T|F)\.\)", texto))
    for a in arestas:
        assert usos[(a, "T")] == 1 and usos[(a, "F")] == 1, a
    # toda referência aponta para uma entidade que existe
    definidas = set(re.findall(r"^#(\d+)=", texto, re.M))
    assert set(re.findall(r"#(\d+)", texto)) <= definidas


def test_carimbo_liso_vira_step_com_poucas_faces(tmp_path):
    p = perfil_padrao()
    desenho = Point(0, 0).buffer(15, quad_segs=32).difference(Point(4, 0).buffer(3, quad_segs=16))  # com furo
    malha = c.para_malha(c.construir_carimbo(desenho, Polygon(), p))
    r = malha_para_step(malha, tmp_path / "carimbo.step", "carimbo")
    texto = (tmp_path / "carimbo.step").read_text(encoding="ascii")
    _checar_step(texto)
    assert r["solidos"] == 1
    # topo e fundo viram UMA face cada (o topo com o furo), o resto são as laterais
    n_lados = len(desenho.exterior.coords) - 1 + len(desenho.interiors[0].coords) - 1
    assert r["faces"] == n_lados + 2
    assert texto.count("FACE_BOUND(") == 2  # furo no topo e no fundo


def test_api_baixa_step_do_carimbo_e_exporta_junto(client, tmp_path):
    pid, papeis, _ = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    corpo = {"tipo": "conjunto", "papeis": papeis, "perfil": perfil, "largura_mm": 40, "carimbo_liso": True}
    assert client.post(f"/api/projects/{pid}/generate", json=corpo).status_code == 200
    r = client.get(f"/api/projects/{pid}/step/carimbo.stl")
    assert r.status_code == 200 and "carimbo.step" in r.headers.get("content-disposition", "")
    _checar_step(r.text)
    assert client.get(f"/api/projects/{pid}/step/vetor.svg").status_code == 400
    assert client.get(f"/api/projects/{pid}/step/nada.stl").status_code == 404
    exp = client.post(f"/api/projects/{pid}/export", json={"pasta_destino": str(tmp_path)}).json()
    assert "carimbo.step" in exp["arquivos"]
