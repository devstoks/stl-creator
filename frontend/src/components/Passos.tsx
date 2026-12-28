import { Icone, type NomeIcone } from "./Icones";

export const PASSOS: { n: number; titulo: string; sub: string; icone: NomeIcone }[] = [
  { n: 1, titulo: "Imagem", sub: "Escolha o desenho", icone: "upload" },
  { n: 2, titulo: "Peças", sub: "Clique no que usar", icone: "forma" },
  { n: 3, titulo: "Produto", sub: "Tipo e tamanho", icone: "regua" },
  { n: 4, titulo: "Resultado", sub: "Veja em 3D e salve", icone: "cubo" },
];

interface Props {
  atual: number;
  /** maior etapa já liberada */
  liberado: number;
  onIr: (n: number) => void;
}

/** Abas das etapas no topo: feita ✓, atual em destaque, bloqueada apagada. */
export default function Passos({ atual, liberado, onIr }: Props) {
  return (
    <nav className="passos" aria-label="Etapas">
      {PASSOS.map((p) => {
        const feito = p.n < atual && p.n <= liberado;
        const ativo = p.n === atual;
        return (
          <button key={p.n} className={`passo ${ativo ? "ativo" : ""} ${feito ? "feito" : ""}`} disabled={p.n > liberado}
                  onClick={() => onIr(p.n)} aria-current={ativo ? "step" : undefined} title={p.sub}>
            {feito ? <Icone nome="check" tam={16} /> : <span>{p.n}</span>}<b>{p.titulo}</b>
          </button>
        );
      })}
    </nav>
  );
}
