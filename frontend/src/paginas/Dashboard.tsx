import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { get, query } from "../api/cliente";
import type { Dashboard as Dados, Faixa } from "../api/tipos";
import { Campo, Carregando, EstadoVazio, MensagemErro } from "../componentes/Comuns";
import { data, FAIXA } from "../util/formato";

const FAIXAS: Faixa[] = ["BAIXO", "MEDIO", "ALTO"];
const COR: Record<Faixa, string> = { BAIXO: "cor-baixo", MEDIO: "cor-medio", ALTO: "cor-alto" };

export function Dashboard() {
  const [f, setF] = useState({ inicio: "", fim: "" });
  const [d, setD] = useState<Dados | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  useEffect(() => {
    get<Dados>(`/dashboard${query(f)}`).then(setD).catch(setErro);
  }, [f]);

  if (erro) return <MensagemErro erro={erro} />;
  if (!d) return <Carregando />;
  const maxDia = Math.max(1, ...d.evolucao.map((e) => e.total));

  return (
    <>
      <h1>Dashboard</h1>
      <p className="sub">Período: {data(d.inicio)} a {data(d.fim)} (padrão: últimos 30 dias).</p>
      <div className="cartao linha">
        <Campo rotulo="De"><input type="date" value={f.inicio} onChange={(e) => setF({ ...f, inicio: e.target.value })} /></Campo>
        <Campo rotulo="Até"><input type="date" value={f.fim} onChange={(e) => setF({ ...f, fim: e.target.value })} /></Campo>
      </div>

      <div className="kpis">
        <div className="kpi"><div className="kpi-valor">{d.totalPredicoes}</div><div className="kpi-rotulo">predições no período</div></div>
        {FAIXAS.map((x) => (
          <div className="kpi" key={x}>
            <div className="kpi-valor">{d.porFaixa[x]} <small style={{ fontSize: "1rem" }}>({d.percentualPorFaixa[x]}%)</small></div>
            <div className="kpi-rotulo">{FAIXA[x].icone} risco {FAIXA[x].rotulo.toLowerCase()}</div>
          </div>
        ))}
        <div className="kpi">
          <div className="kpi-valor">{d.revisoesEmAberto}</div>
          <div className="kpi-rotulo">revisões em aberto{d.revisoesAtrasadas > 0 && <strong style={{ color: "var(--critico)" }}>, {d.revisoesAtrasadas} atrasada(s)</strong>}</div>
        </div>
      </div>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Distribuição por faixa</h2>
        <div className="barra" role="img" aria-label={FAIXAS.map((x) => `${FAIXA[x].rotulo}: ${d.percentualPorFaixa[x]}%`).join(", ")}>
          {FAIXAS.map((x) => d.porFaixa[x] > 0 && (
            <div key={x} className={COR[x]} style={{ flex: d.porFaixa[x] }} title={`${FAIXA[x].rotulo}: ${d.porFaixa[x]}`} />
          ))}
        </div>
        <div className="legenda">
          {FAIXAS.map((x) => <span key={x}><i className={COR[x]} />{FAIXA[x].rotulo} — {d.porFaixa[x]} ({d.percentualPorFaixa[x]}%)</span>)}
        </div>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Evolução diária</h2>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 3, height: 160, borderBottom: "1px solid var(--borda)" }}>
          {d.evolucao.map((e) => (
            <div key={e.dia} title={`${data(e.dia)}: ${e.total} (alto ${e.alto}, médio ${e.medio}, baixo ${e.baixo})`}
              style={{ flex: 1, display: "flex", flexDirection: "column-reverse", height: `${(100 * e.total) / maxDia}%`, gap: e.total ? 2 : 0 }}>
              {FAIXAS.map((x) => {
                const v = x === "BAIXO" ? e.baixo : x === "MEDIO" ? e.medio : e.alto;
                return v > 0 ? <div key={x} className={COR[x]} style={{ flex: v, borderRadius: x === "ALTO" ? "3px 3px 0 0" : 0 }} /> : null;
              })}
            </div>
          ))}
        </div>
        <div className="legenda" style={{ justifyContent: "space-between" }}>
          <span>{data(d.inicio)}</span><span>passe o mouse nas barras para ver o dia</span><span>{data(d.fim)}</span>
        </div>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Por usuário</h2>
        <div className="tabela-wrap">
          <table>
            <thead><tr><th>Usuário</th><th className="num">Predições</th><th className="num">Risco alto</th><th className="num">% alto</th></tr></thead>
            <tbody>
              {d.porUsuario.map((u) => (
                <tr key={u.usuarioId}>
                  <td>{u.nome}</td><td className="num">{u.total}</td><td className="num">{u.alto}</td>
                  <td className="num">{u.total ? Math.round((1000 * u.alto) / u.total) / 10 : 0}%</td>
                </tr>
              ))}
              {d.porUsuario.length === 0 && <tr><td colSpan={4}><EstadoVazio titulo="Sem predições no período">Amplie o período acima ou <Link to="/nova">faça uma análise</Link>.</EstadoVazio></td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
