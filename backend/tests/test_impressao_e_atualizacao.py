"""Cortador sem partes no ar, pacote de downloads e atualização automática."""
import io
import zipfile

from shapely.geometry import Point, box

from app.models.perfil import perfil_padrao
from app.services.mesh_generation import construtor as c
from app.services.validation.validador import _sem_apoio
from test_relevo import _importar


def test_fenda_estreita_nao_deixa_parede_no_ar(monkeypatch):
    p = perfil_padrao()
    desenho = box(0, 0, 30, 25).difference(box(14, 8, 15.5, 25))  # fenda de 1,5 mm
    assert _sem_apoio(c.para_malha(c.construir_cortador(desenho, p))) == (0, None)
    # sem a correção, a verificação pega a parede pendurada (garante que a checagem funciona)
    monkeypatch.setattr(c, "contorno_cortador", lambda d, p: d)
    soltas, z = _sem_apoio(c.para_malha(c.construir_cortador(desenho, p)))
    assert z is not None and z > 1.5


def test_fechamento_nao_muda_cantos_nem_formas_normais():
    p = perfil_padrao()
    for d in (box(0, 0, 30, 30).difference(box(15, 15, 30, 30)), Point(0, 0).buffer(15)):
        assert c.contorno_cortador(d, p).symmetric_difference(d).area < 0.01
    larga = box(0, 0, 30, 25).difference(box(14, 8, 18, 25))  # fenda de 4 mm: cortável, continua aberta
    assert c.contorno_cortador(larga, p).symmetric_difference(larga).area < 0.01


def test_pacote_zip_tem_tudo_separado(client):
    pid, papeis, _ = _importar(client)
    perfil = client.get("/api/profiles/padrao-medido").json()
    r = client.post(f"/api/projects/{pid}/generate", json={"tipo": "conjunto", "papeis": papeis, "perfil": perfil,
                                                            "largura_mm": 40, "carimbo_liso": True}).json()
    assert r["imagem_canvas"] == "imagem_canvas.png" and r["desenho_fusion"] == "desenho_fusion.svg"
    svg = client.get(f"/api/projects/{pid}/files/desenho_fusion.svg").text
    assert 'width="40.000mm"' in svg and 'class="linha"' in svg  # olhos/boca do bicho viram linhas
    z = zipfile.ZipFile(io.BytesIO(client.get(f"/api/projects/{pid}/pacote").content))
    nomes = set(z.namelist())
    for n in ("para_imprimir/cortador.stl", "para_imprimir/carimbo.stl", "para_imprimir/cortador_e_carimbo_juntos.stl",
              "para_o_fusion/carimbo.step", "para_o_fusion/cortador.step", "para_o_fusion/cortador_e_carimbo_juntos.step",
              "para_o_fusion/desenho_na_medida.svg", "para_o_fusion/imagem_para_canvas.png", "LEIA-ME.txt"):
        assert n in nomes, n
    assert "40,0 mm" in z.read("LEIA-ME.txt").decode("utf-8")
    # o STEP do cortador usa a versão leve (bem menos faces)
    assert len(z.read("para_o_fusion/cortador.step")) < 0.5 * 40e6


def test_atualizacao_compara_versoes(monkeypatch):
    from app.core import config
    from app.services import atualizacao as a
    from app.versao import numero
    assert numero("v0.10.0") > numero("v0.9.9") > numero("dev") and numero("v1.2") == (1, 2)
    rel = {"tag_name": "v9.9.9", "body": "Novidades", "assets": [{"name": a.NOME_ZIP, "browser_download_url": "https://x/z.zip", "size": 10}]}
    monkeypatch.setattr(a, "VERSAO", "v0.6.0")
    monkeypatch.setattr(config, "EMPACOTADO", False)
    assert a.verificar(lambda: rel)["motivo"] == "desenvolvimento"  # pelo código-fonte: usa git pull
    monkeypatch.setattr(config, "EMPACOTADO", True)
    info = a.verificar(lambda: rel)
    assert info["disponivel"] and info["nova"] == "v9.9.9" and info["url"]
    assert not a.verificar(lambda: {**rel, "tag_name": "v0.6.0"})["disponivel"]
    assert not a.verificar(lambda: {**rel, "assets": []})["disponivel"]

    def sem_internet():
        raise OSError("offline")
    assert a.verificar(sem_internet)["motivo"] == "sem_conexao"


def test_script_de_atualizacao_windows(tmp_path, monkeypatch):
    from app.services import atualizacao as a
    monkeypatch.setattr(a, "SISTEMA", "windows")
    s = a._escrever_script(tmp_path / "novo" / "Biscuit3DStudio", tmp_path / "prog", "Biscuit3DStudio.exe", tmp_path)
    txt = s.read_text(encoding="utf-8")
    assert "robocopy" in txt and "/MIR" not in txt  # nunca apaga nada da pasta do programa
    assert "B3D_SEM_NAVEGADOR=1" in txt and "Biscuit3DStudio.exe" in txt


def test_api_atualizacao_no_codigo_fonte(client):
    assert client.post("/api/update/apply").status_code == 400
    assert client.get("/api/update/status").json()["fase"] == "parado"
    assert "versao" in client.get("/api/health").json()


def test_preferencias_comecam_sem_tema_e_guardam_a_escolha(tmp_path, monkeypatch):
    from app.core import config
    from app.services import preferencias
    monkeypatch.setattr(config, "PASTA_DADOS", tmp_path)
    for nome in ("PASTA_PROJETOS", "PASTA_PERFIS", "PASTA_EXPORTACOES", "PASTA_LOGS"):
        monkeypatch.setattr(config, nome, tmp_path / nome)
    assert preferencias.ler() == {"tema": None, "tutorial_visto": False}
    preferencias.guardar({"tema": "escuro"})
    preferencias.guardar({"tutorial_visto": True, "tema": "roxo"})  # tema inválido é ignorado
    assert preferencias.ler() == {"tema": "escuro", "tutorial_visto": True}
