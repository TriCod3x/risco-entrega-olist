import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { get, query, requisicao } from "../api/cliente";
import type { LogAuditoria, Pagina, Predicao, Usuario } from "../api/tipos";
import { Campo, Carregando, EstadoVazio, FaixaBadge, MensagemErro, Paginacao } from "../componentes/Comuns";
import { dataHora, num, STATUS_REVISAO } from "../util/formato";

/** Só GESTOR (o back-end também bloqueia com 403). */
export function Auditoria() {
  const [aba, setAba] = useState<"predicoes" | "acessos">("predicoes");
  const [usuarios, setUsuarios] = useState<Usuario[]>([]);
  useEffect(() => {
    get<Pagina<Usuario>>("/usuarios?size=200").then((p) => setUsuarios(p.conteudo)).catch(() => setUsuarios([]));
  }, []);

  return (
    <>
      <h1>Auditoria</h1>
      <p className="sub">Histórico geral de predições (imutável) e registro de acessos ao sistema.</p>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={aba === "predicoes"} onClick={() => setAba("predicoes")}>Histórico de predições</button>
        <button role="tab" aria-selected={aba === "acessos"} onClick={() => setAba("acessos")}>Log de acessos e operações</button>
      </div>
      {aba === "predicoes" ? <HistoricoPredicoes usuarios={usuarios} /> : <LogAcessos usuarios={usuarios} />}
    </>
  );
}

function HistoricoPredicoes({ usuarios }: { usuarios: Usuario[] }) {
  const [f, setF] = useState({ inicio: "", fim: "", usuarioId: "", faixa: "", comRevisao: "" });
  const [pagina, setPagina] = useState(0);
  const [dados, setDados] = useState<Pagina<Predicao> | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  const [exportando, setExportando] = useState(false);

  useEffect(() => {
    get<Pagina<Predicao>>(`/predicoes${query({ ...f, page: pagina, size: 20 })}`).then(setDados).catch(setErro);
  }, [f, pagina]);

  const mudar = (k: keyof typeof f) => (e: { target: { value: string } }) => { setPagina(0); setF({ ...f, [k]: e.target.value }); };

  async function exportar() {
    setExportando(true);
    try {
      const r = await requisicao(`/exportacao/predicoes.csv${query({ inicio: f.inicio, fim: f.fim })}`);
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "predicoes_mascarado.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setErro(e);
    } finally {
      setExportando(false);
    }
  }

  return (
    <>
      <div className="cartao linha">
        <Campo rotulo="De"><input type="date" value={f.inicio} onChange={mudar("inicio")} /></Campo>
        <Campo rotulo="Até"><input type="date" value={f.fim} onChange={mudar("fim")} /></Campo>
        <Campo rotulo="Usuário">
          <select value={f.usuarioId} onChange={mudar("usuarioId")}>
            <option value="">Todos</option>
            {usuarios.map((u) => <option key={u.id} value={u.id}>{u.nome}</option>)}
          </select>
        </Campo>
        <Campo rotulo="Faixa">
          <select value={f.faixa} onChange={mudar("faixa")}>
            <option value="">Todas</option><option value="BAIXO">Baixo</option><option value="MEDIO">Médio</option><option value="ALTO">Alto</option>
          </select>
        </Campo>
        <Campo rotulo="Revisão">
          <select value={f.comRevisao} onChange={mudar("comRevisao")}>
            <option value="">Todas</option><option value="true">Só com pedido de revisão</option>
          </select>
        </Campo>
        <button className="btn btn-sec" onClick={exportar} disabled={exportando} title="Região, mês/ano e faixa de valor; sem IDs nem UF">
          {exportando ? "Gerando…" : "Exportar CSV (mascarado)"}
        </button>
      </div>
      <MensagemErro erro={erro} />
      {!dados ? <Carregando /> : (
        <div className="cartao">
          <div className="tabela-wrap">
            <table>
              <thead>
                <tr><th>Quando</th><th>Análise</th><th>Faixa</th><th className="num">Escore</th><th>Fator principal</th><th>Usuário</th><th>Modelo</th><th>Revisão</th></tr>
              </thead>
              <tbody>
                {dados.conteudo.length === 0 && <tr><td colSpan={8}><EstadoVazio titulo="Nenhuma predição encontrada">Amplie o período ou limpe os filtros. <Link to="/nova">Fazer uma análise</Link></EstadoVazio></td></tr>}
                {dados.conteudo.map((p) => (
                  <tr key={p.id}>
                    <td>{dataHora(p.criadoEm)}</td>
                    <td><Link to={`/analises/${p.registroId}`}>#{p.registroId}</Link></td>
                    <td><FaixaBadge faixa={p.faixaRisco} /></td>
                    <td className="num">{num(p.probabilidade, 2)}</td>
                    <td>{p.principaisFatores[0]?.texto ?? "—"}</td>
                    <td>{p.usuario.nome}</td>
                    <td>{p.versaoModelo}</td>
                    <td>{p.statusRevisao ? <Link to={`/revisoes?destaque=${p.revisaoId}`}>{STATUS_REVISAO[p.statusRevisao]}</Link> : "—"}</td>
                  </tr>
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

function LogAcessos({ usuarios }: { usuarios: Usuario[] }) {
  const [f, setF] = useState({ inicio: "", fim: "", usuarioId: "", acao: "" });
  const [pagina, setPagina] = useState(0);
  const [dados, setDados] = useState<Pagina<LogAuditoria> | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  useEffect(() => {
    get<Pagina<LogAuditoria>>(`/auditoria${query({ ...f, page: pagina, size: 30 })}`).then(setDados).catch(setErro);
  }, [f, pagina]);
  const mudar = (k: keyof typeof f) => (e: { target: { value: string } }) => { setPagina(0); setF({ ...f, [k]: e.target.value }); };
  const acoes = ["LOGIN", "LOGIN_FALHOU", "ACESSO_NEGADO", "CRIAR_ANALISE", "ATUALIZAR_ANALISE", "EXCLUIR_ANALISE", "PREDICAO",
    "SOLICITAR_REVISAO", "DECIDIR_REVISAO", "EXPORTAR_CSV", "CRIAR_USUARIO", "ATUALIZAR_USUARIO", "DESATIVAR_USUARIO"];

  return (
    <>
      <div className="cartao linha">
        <Campo rotulo="De"><input type="date" value={f.inicio} onChange={mudar("inicio")} /></Campo>
        <Campo rotulo="Até"><input type="date" value={f.fim} onChange={mudar("fim")} /></Campo>
        <Campo rotulo="Usuário">
          <select value={f.usuarioId} onChange={mudar("usuarioId")}>
            <option value="">Todos</option>
            {usuarios.map((u) => <option key={u.id} value={u.id}>{u.nome}</option>)}
          </select>
        </Campo>
        <Campo rotulo="Ação">
          <select value={f.acao} onChange={mudar("acao")}>
            <option value="">Todas</option>
            {acoes.map((a) => <option key={a}>{a}</option>)}
          </select>
        </Campo>
      </div>
      <MensagemErro erro={erro} />
      {!dados ? <Carregando /> : (
        <div className="cartao">
          <div className="tabela-wrap">
            <table>
              <thead><tr><th>Quando</th><th>Usuário</th><th>Ação</th><th>Recurso</th><th>Resultado</th><th>IP</th><th>Detalhe</th></tr></thead>
              <tbody>
                {dados.conteudo.length === 0 && <tr><td colSpan={7}><EstadoVazio titulo="Nenhum registro de auditoria encontrado">Amplie o período ou limpe os filtros acima.</EstadoVazio></td></tr>}
                {dados.conteudo.map((l) => (
                  <tr key={l.id}>
                    <td>{dataHora(l.criadoEm)}</td>
                    <td>{l.email ?? "—"}</td>
                    <td><code>{l.acao}</code></td>
                    <td>{l.recurso ? `${l.recurso}${l.recursoId ? ` #${l.recursoId}` : ""}` : "—"}</td>
                    <td>{l.sucesso ? "✓ sucesso" : "✗ falha"}</td>
                    <td>{l.ip ?? "—"}</td>
                    <td>{l.detalhe ?? ""}</td>
                  </tr>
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
