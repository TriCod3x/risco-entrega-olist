import type { ReactNode } from "react";
import { ApiError } from "../api/cliente";
import type { Faixa, Pagina } from "../api/tipos";
import { FAIXA } from "../util/formato";

/** Faixa de risco: cor + ícone + texto (nunca só a cor — acessibilidade). */
export function FaixaBadge({ faixa }: { faixa: Faixa }) {
  const f = FAIXA[faixa];
  return (
    <span className={`badge ${f.classe}`}>
      <span aria-hidden="true">{f.icone}</span> {f.rotulo}
    </span>
  );
}

export function Carregando({ texto = "Carregando…" }: { texto?: string }) {
  return <p className="carregando" role="status">{texto}</p>;
}

export function MensagemErro({ erro }: { erro: unknown }) {
  if (!erro) return null;
  const e = erro instanceof ApiError ? erro : null;
  return (
    <div className="alerta alerta-erro" role="alert">
      <strong>{e ? e.corpo.mensagem : "Não foi possível completar a operação."}</strong>
      {e && e.corpo.campos.length > 0 && (
        <ul>
          {e.corpo.campos.map((c, i) => (
            <li key={i}>
              <code>{c.campo}</code>: {c.mensagem}
            </li>
          ))}
        </ul>
      )}
      {e?.status === 503 && <p>O serviço do modelo está fora do ar. Nada foi salvo; tente de novo em instantes.</p>}
    </div>
  );
}

export function Campo({ rotulo, erro, dica, children }: { rotulo: string; erro?: string; dica?: string; children: ReactNode }) {
  return (
    <label className={`campo ${erro ? "campo-invalido" : ""}`}>
      <span className="campo-rotulo">{rotulo}</span>
      {children}
      {dica && !erro && <span className="campo-dica">{dica}</span>}
      {erro && <span className="campo-erro" role="alert">⚠ {erro}</span>}
    </label>
  );
}

/** Estado vazio com mensagem clara (tabelas e listas sem registros). */
export function EstadoVazio({ titulo, children }: { titulo: string; children?: ReactNode }) {
  return (
    <div className="vazio">
      <p className="vazio-titulo">{titulo}</p>
      {children && <p className="vazio-texto">{children}</p>}
    </div>
  );
}

export function Paginacao<T>({ pagina, aoMudar }: { pagina: Pagina<T>; aoMudar: (p: number) => void }) {
  const regs = `${pagina.totalElementos} ${pagina.totalElementos === 1 ? "registro" : "registros"}`;
  if (pagina.totalPaginas <= 1) return <p className="paginacao">{regs}</p>;
  return (
    <nav className="paginacao" aria-label="Paginação">
      <button className="btn btn-sec" disabled={pagina.pagina === 0} onClick={() => aoMudar(pagina.pagina - 1)}>
        Anterior
      </button>
      <span>
        Página {pagina.pagina + 1} de {pagina.totalPaginas}, {regs}
      </span>
      <button className="btn btn-sec" disabled={pagina.pagina + 1 >= pagina.totalPaginas} onClick={() => aoMudar(pagina.pagina + 1)}>
        Próxima
      </button>
    </nav>
  );
}

export function AvisoApoioDecisao() {
  return (
    <p className="alerta alerta-info">
      <strong>Apoio à decisão.</strong> O resultado é uma estimativa do modelo para priorizar pedidos; não é uma certeza
      e não substitui o julgamento da equipe. Se discordar, solicite uma revisão humana.
    </p>
  );
}
