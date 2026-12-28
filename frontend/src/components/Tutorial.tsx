import { useEffect, useState, type CSSProperties, type ReactNode } from "react";

/**
 * Tutorial animado: escurece a tela, ilumina a parte importante e leva uma setinha até ela.
 * As cenas são desenhadas num quadro de 1440x900 que encolhe junto com a janela;
 * o balão de texto fica fora do quadro, para a letra nunca ficar pequena.
 */
const L = 1440, A = 900;
// x, y, largura, altura do destaque · posição do balão · cena · título · texto
type Passo = [number, number, number, number, number, number, 1 | 2 | 3 | 4, string, string];
const PASSOS: Passo[] = [
  [720, 450, 0, 0, 520, 270, 1, "Vamos aprender juntos", "Em menos de um minuto você vê como um desenho vira cortador."],
  [552, 172, 580, 396, 130, 250, 1, "Comece pela imagem", "Arraste o desenho para este quadro, ou clique para procurar no computador."],
  [256, 16, 610, 62, 300, 120, 1, "São só 4 passos", "Aqui em cima você sempre sabe onde está."],
  [330, 170, 630, 640, 990, 240, 2, "Clique no desenho", "O contorno rosa é a forma que vai cortar a massa."],
  [1068, 202, 240, 126, 640, 190, 2, "Ou clique numa peça", "A peça marcada é a que vai ser usada. Errou? É só desfazer."],
  [512, 88, 256, 316, 800, 190, 3, "Escolha o produto", "Cortador + carimbo faz as duas peças que combinam."],
  [1068, 240, 332, 122, 640, 210, 3, "Diga o tamanho", "A largura é em milímetros. 40 mm são 4 cm."],
  [1068, 792, 332, 72, 640, 560, 3, "Gere o modelo", "Um clique e o programa monta a peça em 3D."],
  [1068, 122, 332, 188, 640, 130, 4, "Confira o selo", "Aprovado: pode salvar. Se aparecer Atenção ou Bloqueado, leia o aviso."],
  [1068, 322, 332, 86, 640, 300, 4, "Baixe os arquivos", "Um único .zip traz o que imprimir e o que abrir no Fusion."],
];

export const FLOR = "M200 40c26 0 44 20 45 44 24-10 52 0 62 24s-2 50-27 60c20 17 22 48 4 67s-48 20-66 2c-6 26-28 42-52 40-23-2-41-20-43-44-23 13-52 5-65-17-13-23-6-50 16-64-22-14-28-43-14-65 14-21 42-28 64-15 3-18 30-32 76-32z";

function Flor({ tam }: { tam: number }) {
  return (
    <svg width={tam} height={tam * 0.8} viewBox="0 0 400 320" aria-hidden="true">
      <path d={FLOR} fill="var(--card2)" stroke="var(--destaque)" strokeWidth="7" />
      <g fill="none" stroke="var(--muted)" strokeWidth="6" strokeLinecap="round"><circle cx="172" cy="150" r="9" /><circle cx="232" cy="150" r="9" /><path d="M178 188q24 24 48 0" /></g>
    </svg>
  );
}

function Caixa({ x, y, w, h, c = "", children }: { x: number; y: number; w: number; h: number; c?: string; children?: ReactNode }) {
  return <div className={`tc ${c}`} style={{ left: x, top: y, width: w, height: h }}>{children}</div>;
}

function Cena({ n }: { n: 1 | 2 | 3 | 4 }) {
  return (
    <>
      <Caixa x={20} y={20} w={220} h={860} c="tc-cartao tc-nav">
        <b>Biscuit <em>3D</em></b>
        {["Criar peça", "Meus projetos", "Medidas", "Palavras", "Configurações"].map((t, i) => <span key={t} className={i === 0 ? "on" : ""}>{t}</span>)}
      </Caixa>
      {["1 · Imagem", "2 · Peças", "3 · Produto", "4 · Resultado"].map((t, i) => (
        <Caixa key={t} x={264 + i * 150} y={24} w={138} h={46} c={`tc-aba ${i + 1 === n ? "tc-escuro" : "tc-cartao"}`}>{t}</Caixa>
      ))}
      {n === 1 && <>
        <Caixa x={264} y={96} w={1156} h={560} c="tc-cartao" />
        <Caixa x={560} y={180} w={564} h={380} c="tc-solta"><Flor tam={200} /><b>Arraste a imagem para cá</b></Caixa>
      </>}
      {n === 2 && <>
        <Caixa x={264} y={96} w={760} h={784} c="tc-cartao"><Flor tam={600} /></Caixa>
        <Caixa x={1048} y={96} w={372} h={784} c="tc-cartao" />
        <Caixa x={1076} y={130} w={316} h={52} c="tc-suave">Forma · Ignorar · Relevo</Caixa>
        <Caixa x={1076} y={210} w={100} h={110} c="tc-marcado">Peça 1</Caixa>
        <Caixa x={1184} y={210} w={100} h={110} c="tc-suave">Peça 2</Caixa>
        <Caixa x={1076} y={800} w={316} h={56} c="tc-escuro">Continuar</Caixa>
      </>}
      {n === 3 && <>
        <Caixa x={264} y={96} w={240} h={300} c="tc-suave">Cortador</Caixa>
        <Caixa x={520} y={96} w={240} h={300} c="tc-marcado">Cortador + carimbo</Caixa>
        <Caixa x={776} y={96} w={240} h={300} c="tc-cartao">Marcador</Caixa>
        <Caixa x={264} y={420} w={752} h={460} c="tc-cartao"><Flor tam={380} /></Caixa>
        <Caixa x={1048} y={96} w={372} h={784} c="tc-cartao" />
        <Caixa x={1076} y={130} w={316} h={70} c="tc-marcado">Base lisa · recomendado</Caixa>
        <Caixa x={1076} y={250} w={316} h={24}>Largura do desenho</Caixa>
        <Caixa x={1076} y={282} w={316} h={70} c="tc-suave tc-grande">−&nbsp;&nbsp;40 mm&nbsp;&nbsp;+</Caixa>
        <Caixa x={1076} y={800} w={316} h={56} c="tc-escuro">Gerar modelo 3D</Caixa>
      </>}
      {n === 4 && <>
        <Caixa x={264} y={96} w={760} h={500} c="tc-cartao"><Flor tam={420} /></Caixa>
        <Caixa x={264} y={620} w={240} h={260} c="tc-marcado">Para imprimir · .stl</Caixa>
        <Caixa x={524} y={620} w={240} h={260} c="tc-cartao">Para o Fusion · .step</Caixa>
        <Caixa x={784} y={620} w={240} h={260} c="tc-suave">Desenho na medida</Caixa>
        <Caixa x={1048} y={96} w={372} h={784} c="tc-cartao" />
        <Caixa x={1076} y={130} w={316} h={170} c="tc-escuro tc-grande">✓ Aprovado</Caixa>
        <Caixa x={1076} y={330} w={316} h={70} c="tc-escuro">Baixar tudo (.zip)</Caixa>
      </>}
    </>
  );
}

const calmo = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

export default function Tutorial({ onFechar }: { onFechar: () => void }) {
  const [i, setI] = useState(0);
  const [pausado, setPausado] = useState(calmo);
  const [tela, setTela] = useState({ w: window.innerWidth, h: window.innerHeight });
  const n = PASSOS.length, ultimo = i === n - 1;

  useEffect(() => {
    const r = () => setTela({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener("resize", r);
    return () => window.removeEventListener("resize", r);
  }, []);
  useEffect(() => {
    const t = (e: KeyboardEvent) => {
      if (e.key === "Escape") onFechar();
      if (e.key === "ArrowRight") { setPausado(true); setI((v) => Math.min(v + 1, n - 1)); }
      if (e.key === "ArrowLeft") { setPausado(true); setI((v) => Math.max(v - 1, 0)); }
    };
    window.addEventListener("keydown", t);
    return () => window.removeEventListener("keydown", t);
  }, [n, onFechar]);
  useEffect(() => {
    if (pausado || ultimo) return;
    const t = setTimeout(() => setI((v) => v + 1), 5000);
    return () => clearTimeout(t);
  }, [i, pausado, ultimo]);

  const [x, y, w, h, bx, by, cena, titulo, texto] = PASSOS[i];
  const s = Math.min(tela.w / L, tela.h / A);
  const ox = (tela.w - L * s) / 2, oy = (tela.h - A * s) / 2;
  const LB = 380, AB = 330; // tamanho aproximado do balão
  const limitar = (v: number, max: number) => Math.max(12, Math.min(v, max));
  let left = ox + bx * s, top = oy + by * s;
  if (w) {
    // em janelas pequenas o balão não pode cobrir o destaque: procura um lado livre
    const hx = ox + x * s, hy = oy + y * s, hw = w * s, hh = h * s;
    const cobre = (l: number, t: number) => l < hx + hw && l + LB > hx && t < hy + hh && t + AB > hy;
    const opcoes: [number, number][] = [[left, top], [hx - LB - 20, hy], [hx + hw + 20, hy], [hx, hy + hh + 20], [hx, hy - AB - 20]];
    const livre = opcoes.map(([l, t]) => [limitar(l, tela.w - LB - 12), limitar(t, tela.h - AB - 12)] as [number, number]).find(([l, t]) => !cobre(l, t));
    if (livre) [left, top] = livre;
  }
  left = limitar(left, tela.w - LB - 12); top = limitar(top, tela.h - AB - 12);
  const px = w ? x + w * 0.55 : 1500, py = h ? y + h * 0.6 : 960;

  return (
    <div className="tutorial" role="dialog" aria-modal="true" aria-label="Tutorial">
      <div className="tut-quadro" style={{ width: L, height: A, transform: `translate(${ox}px, ${oy}px) scale(${s})` }}>
        <Cena n={cena} />
        <div className="tut-foco" style={{ left: x, top: y, width: w, height: h } as CSSProperties} />
        <svg className="tut-seta" width="56" height="56" viewBox="0 0 24 24" aria-hidden="true" style={{ left: px, top: py }}>
          <path d="M5 3l14 8-6 1.5L10 19z" fill="#fff" stroke="#1C1719" strokeWidth="1.5" strokeLinejoin="round" />
        </svg>
      </div>
      <div className="tut-balao" style={{ left, top }} aria-live="polite">
        <span className="tut-cont">Passo {i + 1} de {n}</span>
        <b>{titulo}</b>
        <p>{texto}</p>
        <div className="tut-barra"><i style={{ width: `${((i + 1) / n) * 100}%` }} /></div>
        <div className="tut-botoes">
          <button className="suave" disabled={i === 0} onClick={() => { setPausado(true); setI(i - 1); }}>Voltar</button>
          <button className="rosa" onClick={() => setPausado(!pausado)}>{pausado ? "Tocar" : "Pausar"}</button>
          <button className="principal" onClick={() => (ultimo ? onFechar() : (setPausado(true), setI(i + 1)))}>{ultimo ? "Começar!" : "Próximo"}</button>
        </div>
        <button className="link" onClick={onFechar}>Pular tutorial</button>
      </div>
    </div>
  );
}
