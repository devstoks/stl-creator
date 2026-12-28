import { useState } from "react";
import { api } from "../api";
import { Icone } from "./Icones";
import { EscolhaTema, type Tema } from "./TemaInicial";

type Projeto = { id: string; nome: string; tem_modelo: boolean };

export function CartaoProjeto({ r, onAbrir }: { r: Projeto; onAbrir: (id: string) => void }) {
  return (
    <button className="cartao-proj" onClick={() => onAbrir(r.id)} title={r.nome}>
      <span className="thumb"><img src={api.urlOriginal(r.id)} alt="" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} /></span>
      <b>{r.nome}</b>
      <span className={`selo-proj ${r.tem_modelo ? "pronto" : ""}`}>{r.tem_modelo ? "Modelo pronto" : "Em andamento"}</span>
    </button>
  );
}

export function Projetos({ lista, onAbrir, onNovo }: { lista: Projeto[]; onAbrir: (id: string) => void; onNovo: () => void }) {
  const [busca, setBusca] = useState("");
  const filtrados = lista.filter((r) => r.nome.toLowerCase().includes(busca.trim().toLowerCase()));
  return (
    <>
      <header className="titulo-pagina"><h1>Meus projetos</h1><p>Tudo fica salvo neste computador. Clique para continuar de onde parou.</p></header>
      <input className="busca" placeholder="Procurar pelo nome" aria-label="Procurar projeto" value={busca} onChange={(e) => setBusca(e.target.value)} />
      <div className="grade-proj">
        <button className="cartao-novo" onClick={onNovo}><Icone nome="mais" tam={22} /> Novo projeto</button>
        {filtrados.map((r) => <CartaoProjeto key={r.id} r={r} onAbrir={onAbrir} />)}
      </div>
    </>
  );
}

const GLOSSARIO: [string, string][] = [
  ["Cortador", "A peça com paredes finas que corta a massa no formato do desenho."],
  ["Carimbo", "Acompanha o cortador. Por padrão sai como base reta e lisa, para você modelar por cima."],
  ["Marcador", "Um disco pequeno com o desenho em relevo."],
  ["Forma", "O contorno de fora do desenho. Define o formato do cortador."],
  ["Relevo", "Detalhes levantados no carimbo: olhos, boca, linhas. É opcional."],
  ["Aba", "A borda plana na base do cortador, para fora da parede."],
  ["Perfil de fabricação", "O conjunto de medidas da fábrica. O padrão foi medido nos seus modelos de referência."],
  ["STL", "O arquivo 3D para imprimir."],
  ["STEP", "O arquivo 3D para editar no Fusion 360."],
  ["Fatiador", "Programa que prepara o STL para a impressora (Bambu Studio, por exemplo)."],
  ["mm", "Milímetro. 10 mm são 1 cm."],
];

export function Palavras() {
  return (
    <>
      <header className="titulo-pagina"><h1>Palavras que aparecem no programa</h1><p>Sem complicação.</p></header>
      <dl className="grade-palavras">{GLOSSARIO.map(([t, d]) => <div key={t}><dt>{t}</dt><dd>{d}</dd></div>)}</dl>
    </>
  );
}

interface PropsConfig {
  tema: Tema;
  onTema: (t: Tema) => void;
  onTutorial: () => void;
  versao: string;
  pastaDados: string;
  motor: string;
  onVerificar: () => void;
  avisoAtualizacao: string;
}

export function Configuracoes(p: PropsConfig) {
  return (
    <>
      <header className="titulo-pagina"><h1>Configurações</h1></header>
      <section className="cartao bloco-config"><h2>Aparência</h2><EscolhaTema atual={p.tema} onEscolher={p.onTema} /></section>
      <section className="cartao bloco-config"><h2>Ajuda</h2><p>Reveja o passo a passo animado sempre que quiser.</p>
        <button className="principal" onClick={p.onTutorial}>Ver o tutorial</button></section>
      <section className="cartao bloco-config"><h2>Programa</h2>
        <p>Versão <b>{p.versao || "…"}</b></p>
        <p>Seus arquivos ficam em <b className="caminho-pasta">{p.pastaDados || "…"}</b></p>
        <button className="sec" onClick={p.onVerificar}>Procurar atualização</button>
        {p.avisoAtualizacao && <p role="status">{p.avisoAtualizacao}</p>}
        <p className="dica">{p.motor}</p></section>
    </>
  );
}
