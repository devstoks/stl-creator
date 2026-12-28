import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import EditorContornos, { COR_PAPEL, NOME_PAPEL } from "./components/EditorContornos";
import Dialogo, { type Pergunta } from "./components/Dialogo";
import { Icone, IlustracaoProduto, Logo, type NomeIcone } from "./components/Icones";
import Miniatura from "./components/Miniatura";
import PainelPerfil from "./components/PainelPerfil";
import { CartaoProjeto, Configuracoes, Palavras, Projetos } from "./components/Paginas";
import Passos from "./components/Passos";
import TemaInicial, { type Tema } from "./components/TemaInicial";
import Tutorial from "./components/Tutorial";
import Validacao from "./components/Validacao";
import Visualizador3D from "./components/Visualizador3D";
import type { EstadoAtualizacao, InfoAtualizacao, Papel, ParamMeta, ParamsRelevo, ParamsVetorizacao, Perfil, PreviaRelevo, Resultado, Tipo, Vetor } from "./types";

const PARAMS_VET: ParamsVetorizacao = {
  modo: "auto", limiar: null, inverter: false, suavizacao: 1, fechar_lacunas_px: 7, remover_ruido_px: 2,
  preencher_buracos: false, simplificacao_px: 1.2, area_minima_px: 400, recorte: null,
};
const RELEVO_PADRAO: ParamsRelevo = { ativo: true, modo: "ambos", detalhe: 5, linha_mm: null, margem_borda_mm: 0.5 };
const TAMANHOS_RAPIDOS = [30, 40, 50, 60, 80];
const PECAS_VISIVEIS = 12;

type Carimbo = "liso" | "relevo";
type Tela = "criar" | "projetos" | "medidas" | "palavras" | "config";
const MENU: { id: Tela; nome: string; icone: NomeIcone }[] = [
  { id: "criar", nome: "Criar peça", icone: "forma" },
  { id: "projetos", nome: "Meus projetos", icone: "pasta" },
  { id: "medidas", nome: "Medidas", icone: "regua" },
  { id: "palavras", nome: "Palavras", icone: "livro" },
  { id: "config", nome: "Configurações", icone: "engrenagem" },
];

const converterPapeis = (p?: Record<string, Papel>): Record<number, Papel> =>
  Object.fromEntries(Object.entries(p ?? {}).map(([k, v]) => [Number(k), v]));

const PRODUTOS: { id: Tipo; titulo: string; texto: string }[] = [
  { id: "cortador", titulo: "Cortador", texto: "A peça com paredes finas que corta a massa no formato do desenho." },
  { id: "conjunto", titulo: "Cortador + carimbo", texto: "Duas peças que combinam: o cortador e uma base lisa para o carimbo." },
  { id: "marcador", titulo: "Marcador", texto: "Um disco pequeno com o desenho em relevo." },
];

const TEXTOS: Record<number, { t: string; d: string }> = {
  1: { t: "Escolha a imagem", d: "Arraste o desenho para a tela ou clique para procurar no computador." },
  2: { t: "Escolha a peça do cortador", d: "Clique no desenho ao lado, ou numa das peças abaixo, para usá-la como forma." },
  3: { t: "O que você quer criar?", d: "Escolha o produto e o tamanho. As medidas de fabricação já estão certas." },
  4: { t: "Confira o modelo 3D", d: "Gire o modelo ao lado para conferir. Se estiver bom, baixe os arquivos." },
};

const FERRAMENTAS: { id: Papel; nome: string; texto: string }[] = [
  { id: "externo", nome: "Forma", texto: "Clique na peça que será cortada." },
  { id: "ignorar", nome: "Ignorar", texto: "Clique no que deve ficar de fora." },
  { id: "detalhe", nome: "Relevo à mão", texto: "Levanta um detalhe específico (opcional). O carimbo liso não usa relevo." },
];

export default function App() {
  const [saude, setSaude] = useState<{ ok: boolean | null; texto: string }>({ ok: null, texto: "Verificando o motor local…" });
  const [perfis, setPerfis] = useState<{ id: string; nome: string; protegido: boolean }[]>([]);
  const [metas, setMetas] = useState<ParamMeta[]>([]);
  const [perfilId, setPerfilId] = useState("padrao-medido");
  const [perfil, setPerfil] = useState<Perfil | null>(null);
  const perfilSalvo = useRef("");

  const [tema, setTema] = useState<Tema>("claro");
  const [tela, setTela] = useState<Tela>("criar");
  const [perguntarTema, setPerguntarTema] = useState(false);
  const [pergunta, setPergunta] = useState<Pergunta | null>(null);
  const [pastaDados, setPastaDados] = useState("");
  const [avisoAtualizacao, setAvisoAtualizacao] = useState("");
  const [passo, setPasso] = useState(1);
  const [projeto, setProjeto] = useState<{ id: string; vetor: Vetor } | null>(null);
  const [papeis, setPapeis] = useState<Record<number, Papel>>({});
  const [passado, setPassado] = useState<Record<number, Papel>[]>([]);
  const [futuro, setFuturo] = useState<Record<number, Papel>[]>([]);
  const [selecionado, setSelecionado] = useState<number | null>(null);
  const [paramsVet, setParamsVet] = useState<ParamsVetorizacao>(PARAMS_VET);
  const [ferramenta, setFerramenta] = useState<Papel>("externo");
  const [varias, setVarias] = useState(false);
  const [verTodas, setVerTodas] = useState(false);
  const [mostrarImagem, setMostrarImagem] = useState(true);
  const [mostrarIgn, setMostrarIgn] = useState(true);

  const [tipo, setTipo] = useState<Tipo>("cortador");
  const [largura, setLargura] = useState(30);
  const [altura, setAltura] = useState<number | null>(null);
  const [manter, setManter] = useState(true);
  const [carimbo, setCarimbo] = useState<Carimbo>("liso");

  const [relevoAuto, setRelevoAuto] = useState<ParamsRelevo>(RELEVO_PADRAO);
  const [previa, setPrevia] = useState<PreviaRelevo | null>(null);
  const [previaCarregando, setPreviaCarregando] = useState(false);
  const [previaErro, setPreviaErro] = useState("");

  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [versao, setVersao] = useState(0);
  const [arquivoVisto, setArquivoVisto] = useState("modelo.stl");
  const [ocupado, setOcupado] = useState("");
  const [erro, setErro] = useState("");
  const [recentes, setRecentes] = useState<{ id: string; nome: string; tem_modelo: boolean }[]>([]);
  const [pastaExport, setPastaExport] = useState("");
  const [exportMsg, setExportMsg] = useState("");
  const [arrastando, setArrastando] = useState(false);
  const [tutorial, setTutorial] = useState(false);
  const tutorialVisto = useRef(true);
  const semRevetorizar = useRef(true);
  const [versaoApp, setVersaoApp] = useState("");
  const [atualizacao, setAtualizacao] = useState<InfoAtualizacao | null>(null);
  const [estadoAtu, setEstadoAtu] = useState<EstadoAtualizacao | null>(null);
  const [atuDispensada, setAtuDispensada] = useState(false);

  useEffect(() => { document.documentElement.dataset.tema = tema; }, [tema]);
  // primeira vez: pergunta o tema; depois mostra o tutorial uma única vez
  useEffect(() => {
    api.preferencias().then((p) => {
      tutorialVisto.current = p.tutorial_visto;
      if (!p.tema) { setPerguntarTema(true); return; }
      setTema(p.tema);
      if (!p.tutorial_visto) setTutorial(true);
    }).catch(() => { /* segue no tema claro */ });
  }, []);
  const mudarTema = (t: Tema) => { setTema(t); api.guardarPreferencias({ tema: t }).catch(() => setErro("Não consegui guardar a sua escolha de tema.")); };
  const primeiroTema = (t: Tema) => { mudarTema(t); setPerguntarTema(false); if (!tutorialVisto.current) setTutorial(true); };

  const tratar = useCallback(async <T,>(rotulo: string, fn: () => Promise<T>): Promise<T | undefined> => {
    setErro(""); setOcupado(rotulo);
    try { return await fn(); } catch (e) { setErro((e as Error).message); } finally { setOcupado(""); }
  }, []);

  const carregarPerfil = useCallback(async (id: string) => {
    const p = await api.perfil(id);
    setPerfilId(id); setPerfil(p); perfilSalvo.current = JSON.stringify(p);
  }, []);

  const atualizarListas = useCallback(async () => {
    const [pf, pj] = await Promise.all([api.perfis(), api.projetos()]);
    setPerfis(pf.perfis); setMetas(pf.parametros); setRecentes(pj.projetos);
  }, []);

  useEffect(() => {
    api.saude().then((s) => {
      setSaude({ ok: true, texto: `Motor local ativo · ${Object.entries(s.dependencias).map(([k, v]) => `${k} ${v}`).join(" · ")}` });
      setVersaoApp(s.versao);
      setPastaDados(s.pasta_dados);
      api.verificarAtualizacao().then(setAtualizacao).catch(() => { /* sem internet: segue normal */ });
    })
      .catch(() => setSaude({ ok: false, texto: "Servidor local não encontrado" }));
    tratar("Carregando…", async () => { await atualizarListas(); await carregarPerfil("padrao-medido"); });
  }, [atualizarListas, carregarPerfil, tratar]);

  const fecharTutorial = useCallback(() => {
    setTutorial(false); tutorialVisto.current = true;
    api.guardarPreferencias({ tutorial_visto: true }).catch(() => {});
  }, []);
  const procurarAtualizacao = async () => {
    setAvisoAtualizacao("Procurando…");
    try {
      const info = await api.verificarAtualizacao();
      setAtualizacao(info); setAtuDispensada(false);
      setAvisoAtualizacao(info.disponivel ? `Há uma versão nova: ${info.nova}. Use o botão no topo da tela.`
        : info.motivo === "sem_conexao" ? "Não consegui verificar. Confira a internet." : "Você já está na versão mais recente disponível.");
    } catch (e) { setAvisoAtualizacao((e as Error).message); }
  };

  // ---------- atualização automática ----------
  const atualizarAgora = () => {
    if (!atualizacao?.nova) return;
    setPergunta({
      titulo: `Instalar a versão ${atualizacao.nova} agora?`,
      texto: "O programa vai fechar e abrir de novo sozinho em menos de um minuto. Seus projetos ficam salvos.",
      confirmar: "Atualizar agora",
      onOk: async () => { try { setEstadoAtu(await api.aplicarAtualizacao()); } catch (e) { setErro((e as Error).message); } },
    });
  };
  useEffect(() => {
    if (!estadoAtu || estadoAtu.fase === "parado" || estadoAtu.fase === "erro") return;
    let vivo = true;
    const inicio = Date.now();
    const t = setInterval(async () => {
      if (estadoAtu.fase !== "reiniciando") {
        try { const e = await api.estadoAtualizacao(); if (vivo) setEstadoAtu(e); } catch { /* servidor reiniciando */ }
        return;
      }
      // reiniciando: espera a versão nova responder e recarrega a página
      try {
        const s = await api.saude();
        if (s.versao && s.versao !== versaoApp) window.location.reload();
      } catch { /* ainda fechado */ }
      if (vivo && Date.now() - inicio > 120000) setEstadoAtu({ ...estadoAtu, fase: "erro", erro: "", mensagem: "A versão nova está demorando para abrir. Abra o Biscuit 3D Studio de novo pelo ícone." });
    }, 1200);
    return () => { vivo = false; clearInterval(t); };
  }, [estadoAtu, versaoApp]);

  // ---------- importação / vetorização ----------
  const aplicarVetor = (v: Vetor) => {
    setPapeis(converterPapeis(v.papeis)); setPassado([]); setFuturo([]); setSelecionado(null);
  };
  const importar = (arq: File) => tratar("Lendo a imagem e encontrando os contornos…", async () => {
    const r = await api.importar(arq);
    semRevetorizar.current = true;
    setParamsVet(PARAMS_VET);
    setProjeto({ id: r.projeto_id, vetor: r }); aplicarVetor(r);
    setResultado(null); setExportMsg(""); setFerramenta("externo"); setVarias(false); setVerTodas(false);
    setTela("criar"); setPasso(2);
    await atualizarListas();
  });

  useEffect(() => {
    if (!projeto || projeto.vetor.tipo_arquivo === "svg") return;
    if (semRevetorizar.current) { semRevetorizar.current = false; return; }
    const t = setTimeout(() => tratar("Atualizando os contornos…", async () => {
      const v = await api.revetorizar(projeto.id, paramsVet);
      setProjeto({ id: projeto.id, vetor: v }); aplicarVetor(v);
    }), 450);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paramsVet]);

  const restaurarVetor = () => { semRevetorizar.current = false; setParamsVet({ ...PARAMS_VET }); };

  // ---------- escolha das peças ----------
  const aplicarPapeis = (novos: Record<number, Papel>) => { setPassado((p) => [...p, papeis]); setFuturo([]); setPapeis(novos); };
  const mudarPapel = (id: number, papel: Papel) => aplicarPapeis({ ...papeis, [id]: papel });
  const clicarContorno = (id: number) => {
    const atual = papeis[id] ?? "ignorar";
    if (ferramenta === "externo") {
      if (varias) return mudarPapel(id, atual === "externo" ? "ignorar" : "externo");
      const novos: Record<number, Papel> = {};
      for (const [k, v] of Object.entries(papeis)) novos[Number(k)] = v === "externo" ? "ignorar" : v;
      novos[id] = "externo";
      return aplicarPapeis(novos);
    }
    if (ferramenta === "detalhe") return mudarPapel(id, atual === "detalhe" ? "ignorar" : "detalhe");
    return mudarPapel(id, "ignorar");
  };
  const definirTodos = (papel: Papel) => {
    if (!projeto) return;
    aplicarPapeis(Object.fromEntries(projeto.vetor.contornos.map((c) => [c.id, papel])));
  };
  const desfazer = () => { if (!passado.length) return; setFuturo((f) => [papeis, ...f]); setPapeis(passado[passado.length - 1]); setPassado((p) => p.slice(0, -1)); };
  const refazer = () => { if (!futuro.length) return; setPassado((p) => [...p, papeis]); setPapeis(futuro[0]); setFuturo((f) => f.slice(1)); };

  // ---------- perfis ----------
  const alterado = perfil ? JSON.stringify(perfil) !== perfilSalvo.current : false;
  const mudarParam = (k: string, v: number | boolean) => setPerfil((p) => (p ? { ...p, [k]: Number.isNaN(v) ? 0 : v } : p));
  const salvarPerfil = () => tratar("Salvando perfil…", async () => { await api.atualizarPerfil(perfilId, perfil!); perfilSalvo.current = JSON.stringify(perfil); await atualizarListas(); });
  const salvarComo = () => setPergunta({
    titulo: "Dê um nome para o novo perfil", campo: `${perfil?.nome ?? "Perfil"} (cópia)`, confirmar: "Salvar",
    onOk: (nome) => tratar("Salvando perfil…", async () => {
      const r = await api.criarPerfil({ ...perfil!, nome }); await atualizarListas(); await carregarPerfil(r.id);
    }),
  });
  const excluirPerfil = () => setPergunta({
    titulo: "Excluir este perfil?", texto: "Essa ação não pode ser desfeita.", confirmar: "Excluir", perigo: true,
    onOk: () => tratar("Excluindo perfil…", async () => { await api.excluirPerfil(perfilId); await atualizarListas(); await carregarPerfil("padrao-medido"); }),
  });

  // ---------- geração ----------
  const contagem = (papel: Papel) => Object.values(papeis).filter((p) => p === papel).length;
  const nForma = contagem("externo"), nRelevo = contagem("detalhe");
  const podeGerar = !!projeto && !!perfil && (tipo === "marcador" ? nForma + nRelevo > 0 : nForma > 0);
  const ehSvg = projeto?.vetor.tipo_arquivo === "svg";
  // no SVG não existe relevo automático: o carimbo sempre sai liso
  const carimboLiso = tipo === "conjunto" && (carimbo === "liso" || !!ehSvg);
  const relevoAutoLigado = tipo === "conjunto" && carimbo === "relevo" && !ehSvg;
  const focoForma = useMemo<[number, number, number, number] | null>(() => {
    if (!projeto) return null;
    const cs = projeto.vetor.contornos.filter((c) => papeis[c.id] === "externo");
    if (!cs.length) return null;
    const x0 = Math.min(...cs.map((c) => c.bbox[0])), y0 = Math.min(...cs.map((c) => c.bbox[1]));
    const x1 = Math.max(...cs.map((c) => c.bbox[0] + c.bbox[2])), y1 = Math.max(...cs.map((c) => c.bbox[1] + c.bbox[3]));
    return [x0, y0, x1 - x0, y1 - y0];
  }, [projeto, papeis]);
  useEffect(() => {
    if (passo !== 3 || !relevoAutoLigado || !relevoAuto.ativo || !projeto || !perfil || nForma === 0) {
      setPrevia(null); setPreviaErro(""); setPreviaCarregando(false); return;
    }
    let vivo = true;
    const t = setTimeout(async () => {
      setPreviaCarregando(true); setPreviaErro("");
      try {
        const r = await api.previaRelevo(projeto.id, { papeis, perfil, largura_mm: largura, params: relevoAuto });
        if (vivo) setPrevia(r);
      } catch (e) {
        if (vivo) { setPreviaErro((e as Error).message); setPrevia(null); }
      } finally { if (vivo) setPreviaCarregando(false); }
    }, 500);
    return () => { vivo = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [passo, relevoAutoLigado, relevoAuto, projeto?.id, papeis, largura, perfil, nForma]);

  const gerar = async () => {
    const ok = await tratar("Gerando o modelo 3D…", async () => {
      const r = await api.gerar(projeto!.id, { tipo, papeis, perfil, largura_mm: largura, altura_mm: manter ? null : altura, manter_proporcao: manter,
        carimbo_liso: carimboLiso, relevo_auto: { ...relevoAuto, ativo: relevoAutoLigado && relevoAuto.ativo } });
      setResultado(r); setVersao((v) => v + 1); setArquivoVisto("modelo.stl"); setExportMsg("");
      await atualizarListas();
      return true;
    });
    if (ok) setPasso(4);
  };

  // ---------- projetos ----------
  const abrir = (id: string) => tratar("Abrindo projeto…", async () => {
    const p = await api.abrir(id);
    semRevetorizar.current = true;
    const ui = p.estado_ui ?? {};
    setProjeto({ id: p.id, vetor: p.vetor });
    setPapeis(converterPapeis(ui.papeis ?? p.vetor.papeis)); setPassado([]); setFuturo([]); setVerTodas(false);
    setParamsVet(ui.paramsVet ?? PARAMS_VET);
    setTipo(ui.tipo ?? p.projeto?.requisicao?.tipo ?? "cortador");
    setLargura(ui.largura ?? p.projeto?.requisicao?.largura_mm ?? 30);
    setAltura(ui.altura ?? null); setManter(ui.manter ?? true);
    setCarimbo(ui.carimbo === "relevo" ? "relevo" : "liso");
    setRelevoAuto(ui.relevoAuto ?? RELEVO_PADRAO); setPrevia(null);
    if (ui.perfil) setPerfil(ui.perfil);
    const res = (p.projeto as { resultado?: Resultado } | null)?.resultado ?? null;
    setResultado(res); setVersao((v) => v + 1); setArquivoVisto("modelo.stl"); setExportMsg("");
    setTela("criar"); setPasso(res ? 4 : 2);
  });
  const zerarProjeto = () => {
    semRevetorizar.current = true;
    setProjeto(null); setPapeis({}); setPassado([]); setFuturo([]); setResultado(null); setExportMsg("");
    setSelecionado(null); setParamsVet(PARAMS_VET); setRelevoAuto(RELEVO_PADRAO); setCarimbo("liso"); setPrevia(null);
    setTela("criar"); setPasso(1);
  };
  const novoProjeto = () => {
    if (!projeto) return zerarProjeto();
    setPergunta({ titulo: "Começar um projeto novo?", texto: "O projeto atual fica salvo em “Meus projetos”.", confirmar: "Começar novo", onOk: zerarProjeto });
  };
  useEffect(() => {
    if (!projeto) return;
    const t = setTimeout(() => { api.salvarEstado(projeto.id, { papeis, paramsVet, tipo, largura, altura, manter, perfil, relevoAuto, carimbo }).catch(() => {}); }, 800);
    return () => clearTimeout(t);
  }, [projeto, papeis, paramsVet, tipo, largura, altura, manter, perfil, relevoAuto, carimbo]);

  const exportar = () => tratar("Salvando os arquivos…", async () => {
    const r = await api.exportar(projeto!.id, pastaExport.trim() || null);
    setExportMsg(`Salvo em: ${r.pasta}  (${r.arquivos.join(", ")})`);
  });

  // ---------- navegação ----------
  const liberado = !projeto ? 1 : resultado ? 4 : nForma + nRelevo > 0 ? 3 : 2;
  const ir = (n: number) => { if (n <= liberado) setPasso(n); };
  const nomeAmigavel = (arq: string) =>
    arq === "cortador.stl" ? "Cortador" : arq === "carimbo.stl" ? "Carimbo"
      : tipo === "marcador" ? "Marcador" : tipo === "conjunto" ? "Conjunto" : "Cortador";
  const ordemArq = (n: string) => (n === "carimbo.stl" ? 0 : n === "cortador.stl" ? 1 : 2);
  const nomeVisto = resultado?.arquivos.find((a) => a.nome === arquivoVisto) ? arquivoVisto : "modelo.stl";
  const bloqueado = resultado?.status === "BLOQUEADO";
  const diametro = perfil ? Number(perfil.marcador_diametro_mm) : 15;
  const nomeProjeto = recentes.find((r) => r.id === projeto?.id)?.nome ?? (projeto ? "Projeto atual" : "Novo projeto");

  const pecas = useMemo(() => {
    if (!projeto) return [];
    const ord = [...projeto.vetor.contornos].sort((a, b) => b.area - a.area);
    if (verTodas) return ord.slice(0, 80);
    const topo = ord.slice(0, PECAS_VISIVEIS);
    const extras = ord.slice(PECAS_VISIVEIS).filter((c) => (papeis[c.id] ?? "ignorar") !== "ignorar");
    return [...topo, ...extras];
  }, [projeto, papeis, verTodas]);
  const totalPecas = projeto?.vetor.contornos.length ?? 0;

  const soltar = (e: React.DragEvent) => {
    e.preventDefault(); setArrastando(false);
    const f = e.dataTransfer.files[0]; if (f) importar(f);
  };
  const escolherArquivo = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (f) importar(f); e.target.value = "";
  };

  const bloqueante = ocupado.startsWith("Gerando") || ocupado.startsWith("Lendo");
  const dicaFerramenta = FERRAMENTAS.find((f) => f.id === ferramenta)!.texto;

  const comPainel = tela === "criar" && passo > 1 && !!projeto;

  return (
    <div className="app" onDragOver={(e) => { e.preventDefault(); if (e.dataTransfer.types.includes("Files")) setArrastando(true); }}
         onDragLeave={(e) => { if (e.currentTarget === e.target) setArrastando(false); }} onDrop={soltar}>

      <nav className="lateral" aria-label="Menu">
        <div className="marca"><Logo tam={36} /><span>Biscuit <em>3D</em></span></div>
        {MENU.map((m) => (
          <button key={m.id} className={`item-menu ${tela === m.id ? "on" : ""}`} aria-current={tela === m.id ? "page" : undefined} title={m.nome} onClick={() => setTela(m.id)}>
            <Icone nome={m.icone} tam={20} /><span>{m.nome}</span>
          </button>
        ))}
        <button className="btn-tutorial" onClick={() => setTutorial(true)} title="Ver o tutorial">
          <Icone nome="ajuda" tam={22} /><span><b>Ver o tutorial</b><small>Passo a passo animado</small></span>
        </button>
      </nav>

      <div className={`conteudo ${comPainel ? "" : "unica"}`}>
        <main className="centro">
          {tela === "criar" && (
            <div className="topo">
              <Passos atual={passo} liberado={liberado} onIr={ir} />
              {projeto && <span className="nome-proj" title={nomeProjeto}>{nomeProjeto}</span>}
              {projeto && <button className="sec" onClick={novoProjeto}><Icone nome="mais" tam={18} /> Novo</button>}
            </div>
          )}
          {saude.ok === false && <div className="faixa erro" role="alert"><Icone nome="alerta" tam={20} /><span>O motor do programa parou. Feche e abra o Biscuit 3D Studio de novo.</span></div>}
        {atualizacao?.disponivel && !atuDispensada && !estadoAtu && (
            <div className="faixa atualizar" role="status">
              <Icone nome="baixar" tam={20} />
              <span><b>Versão nova disponível: {atualizacao.nova}</b> (você está na {atualizacao.atual}).
                {atualizacao.notas && <details><summary>O que mudou?</summary><pre>{atualizacao.notas}</pre></details>}</span>
              <button className="principal" onClick={atualizarAgora}>Atualizar agora</button>
              <button className="icone-btn" aria-label="Lembrar depois" title="Lembrar depois" onClick={() => setAtuDispensada(true)}><Icone nome="fechar" tam={18} /></button>
            </div>
          )}
          {ocupado && !bloqueante && <div className="faixa ocupado"><span className="spinner p" />{ocupado}</div>}
          {erro && (
            <div className="faixa erro" role="alert">
              <Icone nome="alerta" tam={20} /><span><b>Algo não saiu como esperado.</b> {erro}</span>
              <button className="icone-btn" aria-label="Fechar aviso" onClick={() => setErro("")}><Icone nome="fechar" tam={18} /></button>
            </div>
          )}


          {tela === "projetos" && <Projetos lista={recentes} onAbrir={abrir} onNovo={novoProjeto} />}
          {tela === "palavras" && <Palavras />}
          {tela === "config" && (
            <Configuracoes tema={tema} onTema={mudarTema} onTutorial={() => setTutorial(true)} versao={versaoApp} pastaDados={pastaDados}
              motor={saude.texto} onVerificar={procurarAtualizacao} avisoAtualizacao={avisoAtualizacao} />
          )}
          {tela === "medidas" && (
            <>
              <header className="titulo-pagina"><h1>Medidas de fabricação</h1><p>Você <b>não precisa mexer aqui</b>. O padrão da fábrica foi medido nos seus modelos de referência.</p></header>
              <section className="cartao bloco-config">
                {perfil && <PainelPerfil metas={metas} perfil={perfil} perfis={perfis} perfilId={perfilId} alterado={alterado}
                  onSelecionar={(id) => tratar("Carregando perfil…", () => carregarPerfil(id))} onMudar={mudarParam}
                  onSalvar={salvarPerfil} onSalvarComo={salvarComo} onExcluir={excluirPerfil} />}
              </section>
            </>
          )}

          {/* ---- etapa 1 ---- */}
          {tela === "criar" && passo === 1 && (
            <>
              <section className="cartao heroi">
                <div className="heroi-texto">
                  <h1>Oi! O que vamos criar hoje?</h1>
                  <p>Escolha um desenho. O programa transforma ele em cortador e carimbo para você.</p>
                  <div className="heroi-botoes">
                    <label className="principal grande">
                      <Icone nome="upload" tam={20} /> {projeto ? "Trocar imagem" : "Escolher imagem"}
                      <input type="file" accept=".png,.jpg,.jpeg,.svg" className="oculto" onChange={escolherArquivo} />
                    </label>
                    {projeto ? <button className="rosa grande" onClick={() => setPasso(2)}>Continuar <Icone nome="seta" tam={20} /></button>
                             : <button className="rosa grande" onClick={() => setTutorial(true)}>Me ensina primeiro</button>}
                  </div>
                </div>
                <label className={`dropzone ${arrastando ? "ativo" : ""}`}>
                  {projeto ? <img src={api.urlOriginal(projeto.id)} alt="Imagem carregada" /> : <span className="dz-icone"><Icone nome="upload" tam={36} /></span>}
                  <b>{projeto ? "Imagem carregada" : "Arraste a imagem para cá"}</b>
                  <small>PNG, JPG ou SVG. Nada vai para a internet.</small>
                  <input type="file" accept=".png,.jpg,.jpeg,.svg" hidden onChange={escolherArquivo} />
                </label>
              </section>
              <h2 className="sub">Para ficar bom de primeira</h2>
              <div className="grade-dicas">
                <div className="cartao"><span className="n">1</span><b>Contorno bem claro</b><p>Linhas fortes, fáceis de separar do fundo.</p></div>
                <div className="cartao"><span className="n">2</span><b>Fundo liso</b><p>Branco ou transparente funciona melhor.</p></div>
                <div className="cartao inverso"><span className="n">3</span><b>Uma cartela também serve</b><p>Você escolhe o desenho no próximo passo.</p></div>
              </div>
              {recentes.length > 0 && (
                <>
                  <h2 className="sub">Continuar um projeto</h2>
                  <div className="grade-proj">{recentes.slice(0, 4).map((r) => <CartaoProjeto key={r.id} r={r} onAbrir={abrir} />)}</div>
                </>
              )}
            </>
          )}

          {/* ---- etapa 2 ---- */}
          {tela === "criar" && passo === 2 && projeto && (
            <>
              <div className="cartao-palco">
              <EditorContornos imagemUrl={api.urlOriginal(projeto.id)} vetor={projeto.vetor} papeis={papeis}
                onClicar={clicarContorno} mostrarImagem={mostrarImagem} mostrarContornosIgnorados={mostrarIgn}
                selecionado={selecionado} onSelecionar={setSelecionado}
                dicaClique={ferramenta === "externo" ? "clique para usar como forma" : ferramenta === "detalhe" ? "clique para marcar como relevo" : "clique para ignorar"} />
              </div>
            <div className="acoes-palco">
              <button className="btn-acao" onClick={desfazer} disabled={!passado.length}><Icone nome="desfazer" tam={18} /> Desfazer</button>
              <button className="btn-acao" onClick={refazer} disabled={!futuro.length}><Icone nome="refazer" tam={18} /> Refazer</button>
              <button className="btn-acao" onClick={() => definirTodos("ignorar")} title="Desmarcar todas as peças"><Icone nome="limpar" tam={18} /> Limpar</button>
              <span className="sep" />
              <button className={`btn-acao alterna ${mostrarImagem ? "lig" : ""}`} aria-pressed={mostrarImagem} onClick={() => setMostrarImagem(!mostrarImagem)} title="Mostrar ou esconder a imagem original"><Icone nome="olho" tam={18} /> Imagem</button>
              <button className={`btn-acao alterna ${mostrarIgn ? "lig" : ""}`} aria-pressed={mostrarIgn} onClick={() => setMostrarIgn(!mostrarIgn)} title="Mostrar ou esconder o contorno das peças que você ignorou"><Icone nome="olho" tam={18} /> Ignoradas</button>
            </div>
            </>
          )}

          {/* ---- etapa 3 ---- */}
          {tela === "criar" && passo === 3 && projeto && (
            <>
              <h2 className="sub">O que você quer criar?</h2>
              <div className="grade-produtos" role="radiogroup" aria-label="Produto">
                {PRODUTOS.map((pr) => (
                  <button key={pr.id} role="radio" aria-checked={tipo === pr.id} className={`produto p-${pr.id} ${tipo === pr.id ? "on" : ""}`} onClick={() => setTipo(pr.id)}>
                    <IlustracaoProduto tipo={pr.id} />
                    <b>{pr.titulo}</b><small>{pr.texto}</small>
                    <span className="escolha">{tipo === pr.id ? "✓ Escolhido" : "Escolher"}</span>
                  </button>
                ))}
              </div>
              <div className="cartao-palco">
              <EditorContornos imagemUrl={api.urlOriginal(projeto.id)} vetor={projeto.vetor} papeis={papeis}
                mostrarImagem mostrarContornosIgnorados={false} selecionado={null} onSelecionar={setSelecionado}
                somenteLeitura relevoPrevia={previa?.poligonos} foco={focoForma} />
              </div>
              <div className="acoes-palco">
                <span className="info-palco"><Icone nome="info" tam={18} /> Esta é a peça escolhida{relevoAutoLigado && previa && previa.n_pecas > 0 ? ". Em laranja, o relevo do carimbo." : "."}</span>
                <span className="sep" />
                <button className="btn-acao" onClick={() => setPasso(2)}><Icone nome="voltar" tam={18} /> Mudar a peça</button>
              </div>
            </>
          )}

          {/* ---- etapa 4 ---- */}
          {tela === "criar" && passo === 4 && projeto && (
            <>
              {resultado && resultado.arquivos.length > 1 && (
                <div className="seletor-peca">
                  <div className="segmentado" role="group" aria-label="Ver no 3D">
                    {resultado.arquivos.map((a) => (
                      <button key={a.nome} className={nomeVisto === a.nome ? "on" : ""} onClick={() => setArquivoVisto(a.nome)}>{a.nome === "modelo.stl" ? "Os dois" : nomeAmigavel(a.nome)}</button>
                    ))}
                  </div>
                </div>
              )}
              <div className="cartao-palco">
                <Visualizador3D url={resultado ? api.urlArquivo(projeto.id, nomeVisto, versao) : null} tema={tema} />
              </div>
              {resultado && (
                <div className="grade-baixar">
                  <section className="cartao baixar-imprimir">
                    <h3>Para imprimir</h3><p>Arquivos .stl</p>
                {[...resultado.arquivos].sort((a, b) => Number(a.nome === "modelo.stl") - Number(b.nome === "modelo.stl")).map((a) => {
                  const junto = a.nome === "modelo.stl" && resultado.arquivos.length > 1;
                  return (
                    <a key={a.nome} className={`${junto ? "btn-baixar-sec" : "btn-baixar"} ${bloqueado ? "off" : ""}`} href={bloqueado ? undefined : api.urlArquivo(projeto.id, a.nome, versao)} download={a.nome}>
                      <Icone nome="baixar" tam={20} /> {junto ? "Baixar os dois juntos" : `Baixar ${nomeAmigavel(a.nome).toLowerCase()}`} <small>.stl</small>
                    </a>
                  );
                })}
                  </section>
                  <section className="cartao baixar-fusion">
                    <h3>Para o Fusion</h3><p>Arquivos .step, sólidos para editar</p>
                <div className="botoes-step">
                  {[...resultado.arquivos]
                    .sort((a, b) => ordemArq(a.nome) - ordemArq(b.nome))
                    .map((a) => (
                      <a key={a.nome} className={`${a.nome === "carimbo.stl" || resultado.arquivos.length === 1 ? "btn-baixar" : "btn-baixar-sec"} ${bloqueado ? "off" : ""}`}
                         href={bloqueado ? undefined : api.urlStep(projeto.id, a.nome, versao)} download={a.nome.replace(".stl", ".step")}>
                        <Icone nome="baixar" tam={20} /> {a.nome === "modelo.stl" && resultado.arquivos.length > 1 ? "Os dois juntos" : `Baixar ${nomeAmigavel(a.nome).toLowerCase()}`} <small>.step</small>
                      </a>
                    ))}
                </div>
                  </section>
                  {(resultado.desenho_fusion || resultado.imagem_canvas) && (
                    <section className="cartao baixar-desenho">
                      <h3>Desenho na medida</h3><p>Para desenhar por cima</p>
                    <div className="botoes-step">
                      {resultado.desenho_fusion && (
                        <a className="btn-baixar-sec" href={api.urlArquivo(projeto.id, resultado.desenho_fusion, versao)} download="desenho_na_medida.svg">
                          <Icone nome="baixar" tam={20} /> Linhas do desenho <small>.svg</small>
                        </a>
                      )}
                      {resultado.imagem_canvas && (
                        <a className="btn-baixar-sec" href={api.urlArquivo(projeto.id, resultado.imagem_canvas, versao)} download="imagem_para_canvas.png">
                          <Icone nome="baixar" tam={20} /> Imagem para Canvas <small>.png</small>
                        </a>
                      )}
                    </div>
                    <details className="avancado leve">
                      <summary>Como usar no Fusion</summary>
                      <ol className="passos-fusion">
                        <li><b>SVG (mais fácil):</b> Criar esboço na face de cima do carimbo › Inserir › <b>Inserir SVG</b>. Entra no tamanho exato; se precisar, arraste até o contorno preto ficar sobre a borda. As linhas vermelhas são os detalhes do desenho.</li>
                        {resultado.desenho_mm && <li><b>Imagem:</b> Inserir › <b>Canvas</b> na face de cima. Depois, em Canvases, botão direito › <b>Calibrar</b>: clique na borda esquerda e na direita da imagem e digite <b>{String(resultado.desenho_mm[0]).replace(".", ",")} mm</b>.</li>}
                      </ol>
                    </details>
                    </section>
                  )}
                </div>
              )}
            </>
          )}
        </main>

        {comPainel && projeto && (
          <aside className="direita" aria-label={`Passo ${passo}`}>
            <div className="direita-corpo">
              <header className="titulo-painel">
                <h2>{passo === 3 ? "Carimbo e tamanho" : passo === 4 ? "Resultado" : TEXTOS[passo].t}</h2>
                <p>{passo === 3 ? "As medidas de fabricação já estão certas." : TEXTOS[passo].d}</p>
              </header>

              {passo === 2 && (
                <>
              <div className="ferramentas" role="radiogroup" aria-label="Ferramenta">
                {FERRAMENTAS.map((f) => (
                  <button key={f.id} role="radio" aria-checked={ferramenta === f.id} className={`ferr ${ferramenta === f.id ? "on" : ""}`}
                          style={{ ["--cor" as string]: COR_PAPEL[f.id] }} onClick={() => setFerramenta(f.id)}>
                    <i />{f.nome}
                  </button>
                ))}
              </div>
              <p className="dica-ferr">{dicaFerramenta}</p>
              {ferramenta === "externo" && (
                <label className="check"><input type="checkbox" checked={varias} onChange={(e) => setVarias(e.target.checked)} /><span>Quero usar <b>várias peças juntas</b> como forma</span></label>
              )}

              <div className={`resumo ${nForma === 0 ? "alerta" : ""}`}>
                <b>{nForma}</b> forma{nForma === 1 ? "" : "s"} escolhida{nForma === 1 ? "" : "s"}
                {nRelevo > 0 && <> · <b>{nRelevo}</b> relevo{nRelevo === 1 ? "" : "s"} à mão</>}
                {nForma === 0 && <span> — escolha uma forma para continuar</span>}
              </div>

              <h3 className="sub">Peças encontradas <small>({totalPecas})</small></h3>
              <div className="grade-pecas">
                {pecas.map((c) => {
                  const papel = papeis[c.id] ?? "ignorar";
                  return (
                    <button key={c.id} className={`peca p-${papel} ${selecionado === c.id ? "sel" : ""}`}
                            onClick={() => { setSelecionado(c.id); clicarContorno(c.id); }}
                            title={c.pai !== null ? `Peça ${c.id} · dentro da peça ${c.pai}` : `Peça ${c.id} · peça principal`}>
                      <Miniatura c={c} cor={COR_PAPEL[papel]} />
                      <span className="peca-nome">Peça {c.id}</span>
                      <span className={`selo-papel ${papel}`}>{papel === "externo" ? "Forma" : papel === "detalhe" ? "Relevo" : "Ignorada"}</span>
                    </button>
                  );
                })}
              </div>
              {totalPecas > PECAS_VISIVEIS && (
                <button className="link" onClick={() => setVerTodas(!verTodas)}>{verTodas ? "Mostrar só as maiores" : `Ver todas as ${Math.min(totalPecas, 80)} peças`}</button>
              )}

              {projeto.vetor.tipo_arquivo !== "svg" && (
                <details className="avancado">
                  <summary><Icone nome="engrenagem" tam={18} /> O contorno ficou estranho? Ajustes da imagem</summary>
                  <p className="dica">Modo usado: <b>{projeto.vetor.modo_usado}</b>. Mexa nos controles e o programa refaz os contornos sozinho.</p>
                  <div className="param"><label><span>Como separar o desenho do fundo</span>
                    <select value={paramsVet.modo} onChange={(e) => setParamsVet({ ...paramsVet, modo: e.target.value as ParamsVetorizacao["modo"] })}>
                      <option value="auto">Automático (recomendado)</option><option value="saturacao">Por cor (ignora fundo cinza/xadrez)</option>
                      <option value="limiar">Claro e escuro (desenho preto no branco)</option><option value="alfa">Pela transparência do PNG</option>
                    </select></label></div>
                  <Slider rot="Sensibilidade do contorno" dica="Mude se faltou ou sobrou um pedaço do desenho." v={paramsVet.limiar ?? (paramsVet.modo === "saturacao" ? 40 : 128)} min={1} max={254} on={(v) => setParamsVet({ ...paramsVet, limiar: v })} />
                  <Slider rot="Suavizar bordas" v={paramsVet.suavizacao} min={0} max={6} step={0.5} on={(v) => setParamsVet({ ...paramsVet, suavizacao: v })} />
                  <Slider rot="Simplificar curvas" dica="Mais = contorno mais liso, porém menos fiel." v={paramsVet.simplificacao_px} min={0} max={8} step={0.2} on={(v) => setParamsVet({ ...paramsVet, simplificacao_px: v })} />
                  <Slider rot="Fechar pequenas falhas" v={paramsVet.fechar_lacunas_px} min={0} max={40} on={(v) => setParamsVet({ ...paramsVet, fechar_lacunas_px: v })} />
                  <Slider rot="Ignorar manchas pequenas" dica="Aumente para limpar sujeiras e pontinhos da imagem." v={paramsVet.area_minima_px} min={50} max={20000} step={50} on={(v) => setParamsVet({ ...paramsVet, area_minima_px: v })} />
                  <label className="check"><input type="checkbox" checked={paramsVet.inverter} onChange={(e) => setParamsVet({ ...paramsVet, inverter: e.target.checked })} /> Inverter claro e escuro</label>
                  <label className="check"><input type="checkbox" checked={paramsVet.preencher_buracos} onChange={(e) => setParamsVet({ ...paramsVet, preencher_buracos: e.target.checked })} /> Preencher buracos dentro das peças</label>
                  <button className="sec" onClick={restaurarVetor}>Voltar ao automático</button>
                </details>
              )}
                </>
              )}

              {passo === 3 && (
                <>
              {tipo === "conjunto" && (
                <>
                  <h3 className="sub">Como deve ser o carimbo?</h3>
                  <div className="opcoes" role="radiogroup" aria-label="Carimbo">
                    <button role="radio" aria-checked={carimboLiso} className={`opcao ${carimboLiso ? "on" : ""}`} onClick={() => setCarimbo("liso")}>
                      <span className="opcao-icone"><Icone nome="placa" tam={30} /></span>
                      <span><b>Base lisa <em className="recomendado">recomendado</em></b>
                        <small>Só a placa reta e lisa, sem paredes e sem relevo. Você modela o desenho por cima.</small></span>
                      {carimboLiso && <span className="marca-ok"><Icone nome="check" tam={16} /></span>}
                    </button>
                    <button role="radio" aria-checked={!carimboLiso} className={`opcao ${!carimboLiso ? "on" : ""}`} disabled={!!ehSvg} onClick={() => setCarimbo("relevo")}>
                      <span className="opcao-icone"><Icone nome="forma" tam={30} /></span>
                      <span><b>Com relevo automático</b>
                        <small>{ehSvg ? "Não disponível para arquivos SVG." : "O programa levanta olhos, boca e as linhas do desenho."}</small></span>
                      {!carimboLiso && <span className="marca-ok"><Icone nome="check" tam={16} /></span>}
                    </button>
                  </div>
                  {carimboLiso && nRelevo > 0 && <p className="dica">Os {nRelevo} relevo(s) marcados à mão não entram no carimbo liso.</p>}

                  {!carimboLiso && (
                    <div className="bloco">
                      <div className="segmentado pequeno" role="radiogroup" aria-label="O que levantar">
                        {([["ambos", "Linhas + escuras"], ["linhas", "Só linhas"], ["escuras", "Só escuras"]] as const).map(([m, t]) => (
                          <button key={m} role="radio" aria-checked={relevoAuto.modo === m} className={relevoAuto.modo === m ? "on" : ""} onClick={() => setRelevoAuto({ ...relevoAuto, modo: m })}>{t}</button>
                        ))}
                      </div>
                      <div className="param"><label><span>Quantidade de detalhes: <b>{relevoAuto.detalhe}</b></span>
                        <input type="range" min={1} max={10} value={relevoAuto.detalhe} onChange={(e) => setRelevoAuto({ ...relevoAuto, detalhe: parseInt(e.target.value, 10) })} /></label>
                        <small>Menos = só o essencial. Mais = mais linhas (podem ficar finas para imprimir).</small></div>
                      <p className={`estado-relevo ${previaErro ? "erro" : ""}`} aria-live="polite">
                        {previaCarregando ? <><span className="spinner p" /> Calculando o relevo…</>
                          : previaErro ? previaErro
                          : previa ? (previa.n_pecas > 0 ? `Em laranja no desenho: ${previa.area_mm2} mm² de relevo.` : "Não encontrei detalhes com essas opções. Aumente a quantidade de detalhes.")
                          : ""}
                      </p>
                    </div>
                  )}
                </>
              )}

              {tipo !== "marcador" ? (
                <>
                  <h3 className="sub">Tamanho do desenho</h3>
                  <div className="tamanho">
                    <button className="mini-btn" onClick={() => setLargura((v) => Math.max(5, v - 5))} aria-label="Diminuir"><span className="menos" /></button>
                    <input type="number" min={5} value={largura} onChange={(e) => setLargura(parseFloat(e.target.value) || 0)} aria-label="Largura em milímetros" />
                    <span className="un">mm</span>
                    <button className="mini-btn" onClick={() => setLargura((v) => v + 5)} aria-label="Aumentar"><Icone nome="mais" tam={18} /></button>
                  </div>
                  <div className="chips">
                    {TAMANHOS_RAPIDOS.map((t) => <button key={t} className={`chip ${largura === t ? "on" : ""}`} onClick={() => setLargura(t)}>{t / 10} cm</button>)}
                  </div>
                  <p className="dica">Esta é a <b>largura do desenho</b>. O cortador fica um pouco maior que isso, por causa da parede e da aba.</p>
                  <details className="avancado leve">
                    <summary>Mais opções de tamanho</summary>
                    <label className="check"><input type="checkbox" checked={manter} onChange={(e) => setManter(e.target.checked)} /><span>Manter a proporção original do desenho</span></label>
                    {!manter && <div className="param"><label><span>Altura do desenho (mm)</span>
                      <input type="number" min={5} value={altura ?? ""} onChange={(e) => setAltura(parseFloat(e.target.value) || null)} /></label></div>}
                  </details>
                </>
              ) : (
                <>
                  <h3 className="sub">Tamanho</h3>
                  <p className="dica">No marcador o desenho é ajustado sozinho para caber no disco, que tem <b>{diametro} mm</b> de diâmetro. Esse valor fica nas medidas de fabricação, logo abaixo.</p>
                </>
              )}

                  <button className="sec linha-larga" onClick={() => setTela("medidas")}>
                    <span>Medidas de fabricação<small>{perfis.find((x) => x.id === perfilId)?.nome ?? "perfil"}</small></span> ›
                  </button>
              {!podeGerar && (
                <div className="resumo alerta">
                  {tipo === "marcador" ? "Volte e marque ao menos uma peça como Relevo ou Forma." : "Volte e escolha uma peça como Forma do cortador."}
                </div>
              )}
                </>
              )}

              {passo === 4 && resultado && (
                <>
                  <Validacao r={resultado} />
                  {bloqueado && <p className="erro">Salvamento bloqueado: volte e corrija os problemas.</p>}
                  <a className={`btn-baixar grande-link ${bloqueado ? "off" : ""}`} href={bloqueado ? undefined : api.urlPacote(projeto.id, versao)} download>
                    <Icone nome="baixar" tam={22} /> Baixar tudo num arquivo só <small>.zip</small>
                  </a>
                  <p className="dica">Vem separado em pastas: <b>para imprimir</b> e <b>para o Fusion</b>.</p>
                <details className="avancado leve">
                  <summary><Icone nome="pasta" tam={18} /> Salvar numa pasta do computador</summary>
                  <input placeholder="Pasta de destino (vazio = pasta Biscuit3D/exports)" value={pastaExport} onChange={(e) => setPastaExport(e.target.value)} />
                  <button className="principal" onClick={exportar} disabled={bloqueado || !!ocupado}>Salvar STL, STEP, desenho e medidas</button>
                  {exportMsg && <p className="ok">{exportMsg}</p>}
                  <p className="dica">Nunca sobrescreve: se o nome já existir, cria “-2”, “-3”…</p>
                </details>
                  <div className="proximos">
                    <b>E agora?</b>
                    <ol>
                      <li>Para imprimir, abra o .stl no fatiador (Bambu Studio). Para editar, use o .step no Fusion 360.</li>
                      <li>Faça um <b>teste de impressão</b> antes de produzir em quantidade.</li>
                      <li>Não ficou bom? Volte e ajuste. O projeto continua salvo.</li>
                    </ol>
                  </div>
                </>
              )}
            </div>

            <div className="direita-rodape">
              <button className="sec grande" onClick={() => setPasso(passo - 1)}><Icone nome="voltar" tam={20} /> Voltar</button>
              {passo === 2 && <button className="principal grande" disabled={nForma + nRelevo === 0} onClick={() => setPasso(3)}>Continuar <Icone nome="seta" tam={20} /></button>}
              {passo === 3 && <button className="principal grande" disabled={!podeGerar || !!ocupado} onClick={gerar}><Icone nome="cubo" tam={20} /> Gerar modelo 3D</button>}
              {passo === 4 && <button className="principal grande" onClick={novoProjeto}><Icone nome="novo" tam={20} /> Novo projeto</button>}
            </div>
          </aside>
        )}
      </div>

      {bloqueante && (
        <div className="carregando" role="status">
          <div className="carregando-card"><span className="spinner" /><b>{ocupado}</b><small>Isso leva alguns segundos. Não feche a janela.</small></div>
        </div>
      )}
      {estadoAtu && estadoAtu.fase !== "parado" && (
        <div className="carregando" role="status">
          <div className="carregando-card">
            {estadoAtu.fase === "erro" ? <Icone nome="alerta" tam={36} /> : <span className="spinner" />}
            <b>{estadoAtu.mensagem}</b>
            {estadoAtu.fase === "baixando" && <div className="barra-prog"><i style={{ width: `${estadoAtu.progresso}%` }} /></div>}
            {estadoAtu.fase === "reiniciando" && <small>Uma janelinha preta pode aparecer: é a instalação. A página recarrega sozinha.</small>}
            {estadoAtu.fase === "erro" && <>{estadoAtu.erro && <small>{estadoAtu.erro}</small>}<button className="sec" onClick={() => setEstadoAtu(null)}>Fechar</button></>}
          </div>
        </div>
      )}
      {arrastando && <div className="solte"><Icone nome="upload" tam={44} /><b>Solte a imagem aqui</b></div>}
      {tutorial && <Tutorial onFechar={fecharTutorial} />}
      {pergunta && <Dialogo p={pergunta} onFechar={() => setPergunta(null)} />}
      {perguntarTema && <TemaInicial onEscolher={primeiroTema} />}
    </div>
  );
}

function Slider({ rot, dica, v, min, max, step = 1, on }: { rot: string; dica?: string; v: number; min: number; max: number; step?: number; on: (v: number) => void }) {
  return (
    <div className="param"><label><span>{rot}: <b>{v}</b></span>
      <input type="range" min={min} max={max} step={step} value={v} onChange={(e) => on(parseFloat(e.target.value))} /></label>
      {dica && <small>{dica}</small>}</div>
  );
}
