import { useState } from "react";

/** Perguntas e confirmações dentro do próprio programa (no lugar das caixinhas do navegador). */
export interface Pergunta {
  titulo: string;
  texto?: string;
  confirmar: string;
  perigo?: boolean;
  /** se informado, mostra um campo de texto com este valor inicial */
  campo?: string;
  onOk: (valor: string) => void;
}

export default function Dialogo({ p, onFechar }: { p: Pergunta; onFechar: () => void }) {
  const [valor, setValor] = useState(p.campo ?? "");
  const comCampo = p.campo !== undefined;
  return (
    <div className="modal-fundo" role="dialog" aria-modal="true" aria-label={p.titulo}>
      <form className="modal pequeno" onKeyDown={(e) => { if (e.key === "Escape") onFechar(); }}
            onSubmit={(e) => { e.preventDefault(); if (comCampo && !valor.trim()) return; onFechar(); p.onOk(valor.trim()); }}>
        <h2>{p.titulo}</h2>
        {p.texto && <p>{p.texto}</p>}
        {comCampo && <input autoFocus value={valor} onChange={(e) => setValor(e.target.value)} aria-label={p.titulo} />}
        <div className="modal-botoes">
          <button type="button" className="sec" onClick={onFechar}>Cancelar</button>
          <button type="submit" autoFocus={!comCampo} className={`principal ${p.perigo ? "perigo" : ""}`}>{p.confirmar}</button>
        </div>
      </form>
    </div>
  );
}
