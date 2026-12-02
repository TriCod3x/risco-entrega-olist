import { Fragment, useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { get, patch, query } from "../api/cliente";
import type { Decisao, Faixa, Pagina, Revisao, StatusRevisao } from "../api/tipos";
import { useSessao } from "../auth/Sessao";
import { Campo, Carregando, EstadoVazio, FaixaBadge, MensagemErro, Paginacao } from "../componentes/Comuns";
import { data, dataHora, num, STATUS_REVISAO } from "../util/formato";

function Decidir({ r, aoConcluir }: { r: Revisao; aoConcluir: () => void }) {
  const [status, setStatus] = useState<StatusRevisao>("CONCLUIDA");
  const [decisao, setDecisao] = useState<Decisao>("MANTIDA");
  const [faixa, setFaixa] = useState<Faixa>("MEDIO");
  const [just, setJust] = useState(r.justificativa ?? "");
  const [erro, setErro] = useState<unknown>(null);
  return (
    <div className="cartao" style={{ marginTop: 8 }}>
      <div className="grade">
        <Campo rotulo="Andamento">
          <select value={status} onChange={(e) => setStatus(e.target.value as StatusRevisao)}>
            <option value="EM_ANALISE">Em análise</option>
            <option value="CONCLUIDA">Concluir</option>
          </select>
        </Campo>
        {status === "CONCLUIDA" && (
          <Campo rotulo="Decisão">
            <select value={decisao} onChange={(e) => setDecisao(e.target.value as Decisao)}>
              <option value="MANTIDA">Manter a faixa do modelo</option>
              <option value="ALTERADA">Alterar a faixa</option>
            </select>
          </Campo>
        )}
        {status === "CONCLUIDA" && decisao === "ALTERADA" && (
          <Campo rotulo="Faixa revisada">
            <select value={faixa} onChange={(e) => setFaixa(e.target.value as Faixa)}>
              <option value="BAIXO">Baixo</option><option value="MEDIO">Médio</option><option value="ALTO">Alto</option>
            </select>
          </Campo>
        )}
      </div>
      <Campo rotulo="Justificativa" dica={status === "CONCLUIDA" ? "Obrigatória ao concluir (mín. 10 caracteres)" : "Opcional"}>
        <textarea value={just} onChange={(e) => setJust(e.target.value)} maxLength={1000} />
      </Campo>
      <MensagemErro erro={erro} />
      <button
        className="btn"
        style={{ marginTop: 10 }}
        onClick={async () => {
          try {
            await patch(`/revisoes/${r.id}`, {
              status,
              decisao: status === "CONCLUIDA" ? decisao : undefined,
              faixaRevisada: status === "CONCLUIDA" && decisao === "ALTERADA" ? faixa : undefined,
              justificativa: just.trim() || undefined,
            });
            aoConcluir();
          } catch (e) {
            setErro(e);
          }
        }}
      >
        Salvar decisão
      </button>
    </div>
  );
}

export function Revisoes() {
  const { gestor, usuario } = useSessao();
  const destaque = Number(useSearchParams()[0].get("destaque"));
  const [status, setStatus] = useState<string>("");
  const [pagina, setPagina] = useState(0);
  const [dados, setDados] = useState<Pagina<Revisao> | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  const [aberta, setAberta] = useState<number | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  const carregar = useCallback(() => {
    get<Pagina<Revisao>>(`/revisoes${query({ status, page: pagina, size: 15 })}`).then(setDados).catch(setErro);
  }, [status, pagina]);
  useEffect(carregar, [carregar]);

  return (
    <>
      <h1>Revisões humanas</h1>
      <p className="sub">
        Pedidos de revisão de decisões do modelo (LGPD, art. 20). Prazo de resposta: 15 dias.{" "}
        {gestor ? "Como gestor, você analisa pedidos feitos por outras pessoas." : "Você vê os pedidos que fez."}
      </p>
      <div className="cartao linha">
        <Campo rotulo="Status">
          <select value={status} onChange={(e) => { setPagina(0); setStatus(e.target.value); }}>
            <option value="">Todos</option>
            {Object.entries(STATUS_REVISAO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </Campo>
      </div>
      {aviso && <p className="alerta alerta-ok" role="status">{aviso}</p>}
      <MensagemErro erro={erro} />
      {!dados ? <Carregando /> : dados.conteudo.length === 0 ? <div className="cartao">
          <EstadoVazio titulo={status ? "Nenhuma revisão com esse status" : "Nenhuma revisão ainda"}>
            {gestor ? "Os pedidos feitos por outras pessoas aparecem aqui." : "Para contestar um resultado, abra a análise e use Solicitar revisão humana."}{" "}
            <Link to="/analises">{gestor ? "Ver análises" : "Abrir minhas análises"}</Link>
          </EstadoVazio>
        </div> : (
        <div className="cartao">
          <div className="tabela-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>Análise</th><th>Faixa do modelo</th><th>Motivo</th><th>Pedida por</th><th>Status</th><th>Prazo</th><th>Decisão</th>{gestor && <th />}</tr>
              </thead>
              <tbody>
                {dados.conteudo.map((r) => (
                  <Fragment key={r.id}>
                    <tr style={r.id === destaque ? { outline: "2px solid var(--primaria)" } : undefined}>
                      <td>{r.id}</td>
                      <td><Link to={`/analises/${r.registroId}`}>#{r.registroId}</Link></td>
                      <td><FaixaBadge faixa={r.faixaOriginal} /> <small className="campo-dica">{num(r.probabilidade, 2)}</small></td>
                      <td style={{ maxWidth: 280 }}>{r.motivo}</td>
                      <td>{r.solicitante.nome}<br /><small className="campo-dica">{dataHora(r.criadoEm)}</small></td>
                      <td>{STATUS_REVISAO[r.status]}{r.atrasada && <strong style={{ color: "var(--critico)" }}>, atrasada</strong>}</td>
                      <td>{data(r.prazoLimite)}</td>
                      <td>
                        {r.decisao ? (
                          <>
                            {r.decisao === "MANTIDA" ? "Mantida" : <>Alterada para <FaixaBadge faixa={r.faixaRevisada!} /></>}
                            <br /><small className="campo-dica">{r.revisor?.nome}: {r.justificativa}</small>
                          </>
                        ) : "—"}
                      </td>
                      {gestor && (
                        <td>
                          {r.status !== "CONCLUIDA" && r.solicitante.id !== usuario?.id && (
                            <button className="btn btn-sec" onClick={() => setAberta(aberta === r.id ? null : r.id)}>
                              {aberta === r.id ? "Fechar" : "Analisar"}
                            </button>
                          )}
                          {r.status !== "CONCLUIDA" && r.solicitante.id === usuario?.id && (
                            <small className="campo-dica">Pedida por você: outro gestor analisa</small>
                          )}
                        </td>
                      )}
                    </tr>
                    {aberta === r.id && (
                      <tr>
                        <td colSpan={9}><Decidir r={r} aoConcluir={() => { setAberta(null); setAviso("Decisão salva."); carregar(); }} /></td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
          <Paginacao pagina={dados} aoMudar={setPagina} />
        </div>
      )}
    </>
  );
}
