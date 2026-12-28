"""Relevo automático do carimbo: detalhes de dentro da imagem viram relevo (não uma placa lisa)."""
import numpy as np
import trimesh
from conftest import png_bytes
from shapely.geometry import Point, Polygon


def _bicho(cv2, img):
    """Corpo laranja com dois olhos escuros, uma boca fina escura e uma faixa azul."""
    cv2.circle(img, (200, 200), 150, (30, 140, 240), -1)           # corpo (BGR laranja)
    cv2.circle(img, (150, 160), 24, (20, 20, 20), -1)               # olhos
    cv2.circle(img, (250, 160), 24, (20, 20, 20), -1)
    cv2.ellipse(img, (200, 230), (50, 24), 0, 10, 170, (20, 20, 20), 5)  # boca fina
    cv2.rectangle(img, (90, 285), (310, 315), (220, 160, 40), -1)   # faixa de outra cor


def _importar(client):
    r = client.post("/api/import", files={"arquivo": ("bicho.png", png_bytes(_bicho), "image/png")})
    assert r.status_code == 200, r.text
    d = r.json()
    papeis = {int(k): v for k, v in d["papeis"].items()}
    return d["projeto_id"], papeis, d


def test_funcao_calcula_relevo_dentro_da_forma(client):
    from app.services.vectorization.relevo import ParamsRelevo, calcular_relevo
    dados = png_bytes(_bicho)
    forma = Point(200, 200).buffer(150, quad_segs=32)
    r = calcular_relevo(dados, forma, px_por_mm=150 * 2 / 30, p=ParamsRelevo(), linha_minima_mm=0.8, distancia_minima_mm=0.95)
    g = r["geometria"]
    assert not g.is_empty and r["n_pecas"] >= 1
    assert forma.buffer(0.5).contains(g)                       # nada vaza para fora da forma
    assert g.contains(Point(150, 160)) and g.contains(Point(250, 160))   # olhos levantados
    assert 0.03 < g.area / forma.area < 0.7                     # nem liso, nem tudo
    assert r["area_mm2"] > 5


def test_mais_detalhe_levanta_mais(client):
    from app.services.vectorization.relevo import ParamsRelevo, calcular_relevo
    dados = png_bytes(_bicho)
    forma = Point(200, 200).buffer(150, quad_segs=32)
    a = calcular_relevo(dados, forma, 10.0, ParamsRelevo(detalhe=2), 0.8, 0.95)["area_mm2"]
    b = calcular_relevo(dados, forma, 10.0, ParamsRelevo(detalhe=9), 0.8, 0.95)["area_mm2"]
    assert b >= a


def test_conjunto_com_relevo_automatico_tem_relevo_de_verdade(client):
    pid, papeis, _ = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    corpo = {"tipo": "conjunto", "papeis": papeis, "perfil": perfil, "largura_mm": 40,
             "relevo_auto": {"ativo": True, "modo": "ambos", "detalhe": 5}}
    r = client.post(f"/api/projects/{pid}/generate", json=corpo)
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["status"] in ("APROVADO", "ATENCAO"), res
    assert res["relevo_auto"]["n_pecas"] >= 1
    stl = client.get(f"/api/projects/{pid}/files/carimbo.stl")
    import io
    m = trimesh.load(io.BytesIO(stl.content), file_type="stl")
    base, relevo = 1.5, 3.0
    assert abs(m.bounds[1][2] - (base + relevo)) < 0.05         # relevo chegou a 4,5 mm
    assert m.is_watertight and len(m.faces) > 1000              # não é mais uma placa lisa


def test_sem_relevo_automatico_continua_liso(client):
    pid, papeis, _ = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    corpo = {"tipo": "conjunto", "papeis": papeis, "perfil": perfil, "largura_mm": 40}
    res = client.post(f"/api/projects/{pid}/generate", json=corpo).json()
    stl = client.get(f"/api/projects/{pid}/files/carimbo.stl")
    import io
    m = trimesh.load(io.BytesIO(stl.content), file_type="stl")
    assert abs(m.bounds[1][2] - 1.5) < 0.05 and "relevo_auto" not in res


def test_previa_do_relevo(client):
    pid, papeis, _ = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    r = client.post(f"/api/projects/{pid}/relief", json={"papeis": papeis, "perfil": perfil, "largura_mm": 40,
                                                           "params": {"modo": "ambos", "detalhe": 5}})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["n_pecas"] >= 1 and j["poligonos"] and j["area_mm2"] > 5
    assert all(len(p["pontos"]) >= 4 for p in j["poligonos"])


def test_previa_sem_forma_da_erro_claro(client):
    pid, papeis, _ = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    nenhum = {k: "ignorar" for k in papeis}
    r = client.post(f"/api/projects/{pid}/relief", json={"papeis": nenhum, "perfil": perfil, "largura_mm": 40})
    assert r.status_code == 400 and "Forma" in r.json()["detail"]


def test_carimbo_liso_ignora_todo_relevo(client):
    """Pedido da cliente: no conjunto o carimbo é só a base reta e lisa, mesmo com relevo ligado/marcado."""
    import io
    pid, papeis, d = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    # marca também um contorno interno como relevo à mão e liga o automático: o 'liso' tem que vencer
    corpo = {"tipo": "conjunto", "papeis": papeis, "perfil": perfil, "largura_mm": 40, "carimbo_liso": True,
             "relevo_auto": {"ativo": True, "modo": "ambos", "detalhe": 9}}
    res = client.post(f"/api/projects/{pid}/generate", json=corpo).json()
    assert res["status"] in ("APROVADO", "ATENCAO") and "relevo_auto" not in res
    m = trimesh.load(io.BytesIO(client.get(f"/api/projects/{pid}/files/carimbo.stl").content), file_type="stl")
    assert abs(m.bounds[1][2] - 1.5) < 0.02 and abs(m.bounds[0][2]) < 0.02   # placa de 1,5 mm
    assert m.is_watertight
    # topo plano: todos os vértices do topo estão em z = 1,5 (nada de parede/relevo por cima)
    assert set(np.round(m.vertices[:, 2], 2)) <= {0.0, 1.5}
    # o cortador continua igual (com parede e aba)
    c = trimesh.load(io.BytesIO(client.get(f"/api/projects/{pid}/files/cortador.stl").content), file_type="stl")
    assert c.bounds[1][2] > 9.5
