/** Primeira pergunta, na primeira vez que o programa abre. Depois a troca fica em Configurações. */
export type Tema = "claro" | "escuro";

export function EscolhaTema({ atual, onEscolher }: { atual: Tema | null; onEscolher: (t: Tema) => void }) {
  return (
    <div className="temas" role="radiogroup" aria-label="Tema">
      {([["claro", "Claro", "Branco, rosa e bege"], ["escuro", "Escuro", "Preto com detalhes rosa"]] as const).map(([id, nome, texto]) => (
        <button key={id} type="button" role="radio" aria-checked={atual === id} className={`tema-op ${atual === id ? "on" : ""}`} onClick={() => onEscolher(id)}>
          <span className={`amostra ${id}`} aria-hidden="true"><i /><span><i /><i /></span></span>
          <b>{nome}</b><small>{texto}</small>
        </button>
      ))}
    </div>
  );
}

export default function TemaInicial({ onEscolher }: { onEscolher: (t: Tema) => void }) {
  return (
    <div className="modal-fundo solido" role="dialog" aria-modal="true" aria-label="Escolha o tema">
      <div className="modal">
        <h2>Bem-vindo! Como você prefere ver o programa?</h2>
        <p>Dá para mudar quando quiser, em Configurações.</p>
        <EscolhaTema atual={null} onEscolher={onEscolher} />
      </div>
    </div>
  );
}
