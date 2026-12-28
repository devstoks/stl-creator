"""Orquestra: contornos escolhidos + perfil -> sólidos 3D -> STL -> validação."""
from pathlib import Path
from typing import Dict, List, Literal

from shapely import affinity
from shapely.geometry import MultiLineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ...models.perfil import PerfilFabricacao
from ..geometry_2d import formas as f2d
from ..validation.validador import validar_stl
from . import construtor as c3d

Tipo = Literal["cortador", "marcador", "conjunto"]
ORDEM_STATUS = {"APROVADO": 0, "ATENCAO": 1, "BLOQUEADO": 2}
TOLERANCIA_STEP_MM = 0.1  # degrau da inclinação no STEP (0,1 mm, abaixo do que a impressora reproduz)


class ErroGeracao(ValueError):
    """Erro com mensagem útil para o usuário (sem stack trace)."""


def _svg(geoms: List[BaseGeometry]) -> str:
    """SVG em mm com o desenho usado na geração (Y para baixo, padrão SVG)."""
    todos = [p for g in geoms for p in f2d.partes(g)]
    if not todos:
        return ""
    x0 = min(p.bounds[0] for p in todos); y0 = min(p.bounds[1] for p in todos)
    x1 = max(p.bounds[2] for p in todos); y1 = max(p.bounds[3] for p in todos)
    d = []
    for p in todos:
        for ring in [p.exterior, *p.interiors]:
            pts = [f"{x - x0:.3f},{y1 - y:.3f}" for x, y in ring.coords[:-1]]
            d.append("M" + " L".join(pts) + " Z")
    w, h = x1 - x0, y1 - y0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}mm" height="{h:.3f}mm" '
            f'viewBox="0 0 {w:.3f} {h:.3f}"><path fill-rule="evenodd" d="{" ".join(d)}"/></svg>')


def _svg_fusion(grupos) -> str:
    """Contorno + linhas internas em mm, nas MESMAS coordenadas do STEP (origem do modelo = origem do SVG).
    No Fusion: esboço na face de cima › Inserir SVG: entra no tamanho certo, sem calibrar."""
    caminhos, xs, ys = [], [], []

    def linha(coords, fechar):
        pts = [(x, -y) for x, y in coords]  # SVG tem Y para baixo
        xs.extend(p[0] for p in pts); ys.extend(p[1] for p in pts)
        return "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + (" Z" if fechar else "")

    for contorno, internas in grupos:
        for pp in f2d.partes(contorno):
            for anel in [pp.exterior, *pp.interiors]:
                caminhos.append(("contorno", linha(list(anel.coords)[:-1], True)))
        geoms = getattr(internas, "geoms", [internas]) if not internas.is_empty else []
        for g in geoms:
            if g.geom_type in ("LineString", "LinearRing") and len(g.coords) > 1:
                caminhos.append(("linha", linha(list(g.coords), g.is_ring)))
    if not caminhos:
        return ""
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0, y1 - y0
    corpo = "".join(f'<path class="{c}" d="{d}"/>' for c, d in caminhos)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}mm" height="{h:.3f}mm" '
            f'viewBox="{x0:.3f} {y0:.3f} {w:.3f} {h:.3f}">'
            '<style>path{fill:none;stroke:#000;stroke-width:0.1}.linha{stroke:#d33}</style>'
            f'{corpo}</svg>')


def gerar(pasta: Path, contornos: List[Dict], papeis: Dict[int, str], tipo: Tipo,
          perfil: PerfilFabricacao, largura_mm: float, altura_mm: float = None,
          manter_proporcao: bool = True, relevo_extra_px: BaseGeometry = None, carimbo_liso: bool = False) -> Dict:
    """`relevo_extra_px`: relevo automático (px da imagem) somado ao relevo marcado à mão. Só vale no conjunto.
    `carimbo_liso`: no conjunto, o carimbo sai só como base reta e lisa (nenhum relevo, nem manual nem automático)."""
    polys = {c["id"]: f2d.poligono_de_pontos(c["pontos"]) for c in contornos}
    sel = lambda papel: [polys[i] for i, pp in papeis.items() if pp == papel and i in polys and not polys[i].is_empty]
    externos, detalhes = sel("externo"), sel("detalhe")
    avisos: List[str] = []
    pecas: Dict[str, List] = {"cortador": [], "carimbo": []}  # listas de (Manifold, extensão_esperada)
    desenhos_svg: List[BaseGeometry] = []
    notas: List[str] = []  # informações que não mudam o status
    leves: List = []  # cortadores com menos camadas, só para o STEP (Fusion 360)

    if tipo == "marcador":
        fontes = externos + detalhes
        if not fontes:
            raise ErroGeracao("Selecione pelo menos um contorno para o relevo do marcador.")
        rel = f2d.xor_par_impar(fontes)
        rel = f2d.ajustar_em_disco(_para_mm_livre(rel, largura_mm),
                                   perfil.marcador_diametro_mm, perfil.marcador_margem_mm)
        if perfil.espelhar_marcador:
            rel = f2d.espelhar_x(rel)
        base = c3d.disco(perfil.marcador_diametro_mm)
        avisos += f2d.avisos_geometria(rel, perfil.espessura_minima_linha_mm, perfil.distancia_minima_elementos_mm)
        pecas["carimbo"].append((c3d.construir_marcador(base, rel, perfil),
                                 [perfil.marcador_diametro_mm] * 2))
        desenhos_svg += [base, rel]
        desenho = base
    else:
        if not externos:
            raise ErroGeracao("Marque um contorno como 'externo': é ele que define o formato do cortador.")
        d_px = f2d.uniao_externa(externos)
        rel_px = f2d.xor_par_impar(detalhes) if detalhes else Polygon()
        if tipo == "conjunto" and carimbo_liso:
            rel_px = Polygon()
        elif tipo == "conjunto" and relevo_extra_px is not None and not relevo_extra_px.is_empty:
            rel_px = unary_union([rel_px, relevo_extra_px]) if not rel_px.is_empty else relevo_extra_px
        # linhas de TODOS os contornos dentro da forma (olhos, boca...), para desenhar por cima no Fusion
        aneis = []
        for i, poly in polys.items():
            if papeis.get(i) == "externo" or poly.is_empty or not d_px.contains(poly.representative_point()):
                continue
            for pp in f2d.partes(poly):
                aneis += [pp.exterior, *pp.interiors]
        linhas_px = MultiLineString([list(a.coords) for a in aneis]) if aneis else MultiLineString()
        desenho, (rel, linhas), _ = f2d.normalizar_para_mm(d_px, [rel_px, linhas_px], largura_mm, altura_mm,
                                                          manter_proporcao)
        recorte_px = [float(v) for v in d_px.bounds]
        if perfil.simplificacao_contorno_mm > 0:
            desenho = desenho.simplify(perfil.simplificacao_contorno_mm)
        rel = rel.intersection(desenho) if not rel.is_empty else rel
        if perfil.espelhar_carimbo and not rel.is_empty:
            rel = f2d.espelhar_x(rel)
        if not rel.is_empty:
            avisos += f2d.avisos_geometria(rel, perfil.espessura_minima_linha_mm, perfil.distancia_minima_elementos_mm)
        desenhos_svg += [desenho, rel]
        m = perfil.folga_topo_mm + perfil.espessura_parede_mm + perfil.largura_aba_mm \
            + (perfil.altura_total_mm - perfil.altura_aba_base_mm) * _tan(perfil)
        partes_usadas = []
        for parte in f2d.partes(desenho):
            if parte.area < 1.0:
                continue
            partes_usadas.append(parte)
            x0, y0, x1, y1 = parte.bounds
            if tipo in ("cortador", "conjunto"):
                fechado = c3d.contorno_cortador(parte, perfil).area - parte.area
                if fechado > 0.5:
                    larg = 2 * c3d.raio_fechamento_fendas(perfil)
                    msg = (f"O cortador fechou cantinhos e fendas com menos de {larg:.1f} mm ({fechado:.1f} mm²): ali a "
                           "parede ficaria pendurada no ar e a impressão falharia. O carimbo não muda.")
                    # pouca área = pontas finas de cantos, só informa; muita área = o formato mudou, pede atenção
                    (avisos if fechado > 3.0 else notas).append(msg)
                pecas["cortador"].append((c3d.construir_cortador(parte, perfil),
                                          [x1 - x0 + 2 * m, y1 - y0 + 2 * m]))
                leves.append(c3d.construir_cortador(parte, perfil, tolerancia_mm=TOLERANCIA_STEP_MM))
            if tipo == "conjunto":
                r = rel.intersection(parte) if not rel.is_empty else rel
                pecas["carimbo"].append((c3d.construir_carimbo(parte, r, perfil), [x1 - x0, y1 - y0]))
        if not pecas["cortador"] and not pecas["carimbo"]:
            raise ErroGeracao("O contorno externo ficou pequeno demais depois da conversão para mm.")

    arquivos: List[Dict] = []
    for velho in pasta.glob("*.step"):  # STEP de uma geração anterior não vale mais
        velho.unlink()
    for velho in pasta.glob("_leve_*.stl"):
        velho.unlink()

    def posicoes(ms: List) -> List[float]:
        cx, out = 0.0, []
        for m_ in ms:
            x0, y0, x1, y1 = c3d.caixa_xy(m_)
            out.append((cx - x0, -(y0 + y1) / 2))
            cx += (x1 - x0) + perfil.separacao_pecas_mm
        return out

    def exportar(nome: str, ms: List, esperado=None, n_comp=None, leves_: List = None):
        if not ms:
            return
        pos = posicoes(ms)
        total = c3d.uniao([c3d.deslocar(m_, dx, dy) for m_, (dx, dy) in zip(ms, pos)])
        arq = pasta / nome
        c3d.para_malha(total).export(str(arq), file_type="stl")  # STL binário
        arquivos.append({"nome": nome, "url_nome": nome,
                         "validacao": validar_stl(arq, esperado, n_comp, avisos if nome == "modelo.stl" else None)})
        if leves_ is not None:  # mesma posição, inclinação em menos camadas: STEP bem mais leve
            leve = c3d.uniao([c3d.deslocar(m_, dx, dy) for m_, (dx, dy) in zip(leves_, pos)])
            c3d.para_malha(leve).export(str(pasta / f"_leve_{nome}"), file_type="stl")

    cort = [m for m, _ in pecas["cortador"]]
    carim = [m for m, _ in pecas["carimbo"]]
    todos = cort + carim
    esp1 = None
    if len(todos) == 1:
        esp1 = (pecas["cortador"] or pecas["carimbo"])[0][1]
    exportar("modelo.stl", todos, esp1, len(todos), (leves + carim) if leves else None)
    if tipo == "conjunto":
        exportar("cortador.stl", cort, (pecas["cortador"][0][1] if len(cort) == 1 else None), len(cort), leves)
        exportar("carimbo.stl", carim, (pecas["carimbo"][0][1] if len(carim) == 1 else None), len(carim))

    (pasta / "vetor.svg").write_text(_svg(desenhos_svg), encoding="utf-8")
    if tipo != "marcador":
        # mesmas posições do STEP: carimbo.step no conjunto, modelo.step no cortador
        alvo = carim if tipo == "conjunto" else cort
        pos = posicoes(alvo)
        grupos = []
        for parte, (dx, dy) in zip(partes_usadas, pos):
            dentro = linhas.intersection(parte.buffer(0.05)) if not linhas.is_empty else linhas
            grupos.append((affinity.translate(parte, dx, dy), affinity.translate(dentro, dx, dy)))
        (pasta / "desenho_fusion.svg").write_text(_svg_fusion(grupos), encoding="utf-8")
    status = max((a["validacao"]["status"] for a in arquivos), key=lambda s: ORDEM_STATUS[s])
    resumo = {"tipo": tipo, "status": status, "avisos": avisos, "notas": notas, "arquivos": arquivos}
    if tipo != "marcador":
        x0, y0, x1, y1 = desenho.bounds
        resumo["desenho_mm"] = [round(x1 - x0, 2), round(y1 - y0, 2)]
        resumo["recorte_px"] = recorte_px
    return resumo


def _tan(p: PerfilFabricacao) -> float:
    import math
    return math.tan(math.radians(p.inclinacao_parede_graus))


def _para_mm_livre(g: BaseGeometry, largura_mm: float) -> BaseGeometry:
    """Para marcadores: converte px -> mm só invertendo Y e centralizando (o encaixe no disco ajusta a escala)."""
    out, _, _ = f2d.normalizar_para_mm(g, [], max(largura_mm, 1.0))
    return out
