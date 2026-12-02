import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { get, query } from "../api/cliente";
import type { Analise, Pagina } from "../api/tipos";
import { useSessao } from "../auth/Sessao";
import { Campo, Carregando, EstadoVazio, FaixaBadge, MensagemErro, Paginacao } from "../componentes/Comuns";
import { brl, categoria, dataHora } from "../util/formato";

export function Analises() {
  const { gestor } = useSessao();
  const [pagina, setPagina] = useState(0);
  const [filtro, setFiltro] = useState({ inicio: "", fim: "", codigoPedido: "" });
  const [dados, setDados] = useState<Pagina<Analise> | null>(null);
  const [erro, setErro] = useState<unknown>(null);

  useEffect(() => {
    setErro(null);
    get<Pagina<Analise>>(`/analises${query({ ...filtro, page: pagina, size: 15 })}`).then(setDados).catch(setErro);
  }, [pagina, filtro]);

  return (
    <>
      <h1>{gestor ? "Análises" : "Minhas análises"}</h1>
      <p className="sub">
        {gestor ? "Todas as análises ativas." : "Você vê apenas as análises que registrou."}{" "}
        <Link to="/nova">Nova análise</Link>
      </p>
      <div className="cartao linha">
        <Campo rotulo="Criadas de"><input type="date" value={filtro.inicio} onChange={(e) => { setPagina(0); setFiltro({ ...filtro, inicio: e.target.value }); }} /></Campo>
        <Campo rotulo="até"><input type="date" value={filtro.fim} onChange={(e) => { setPagina(0); setFiltro({ ...filtro, fim: e.target.value }); }} /></Campo>
        <Campo rotulo="Código do pedido"><input value={filtro.codigoPedido} onChange={(e) => { setPagina(0); setFiltro({ ...filtro, codigoPedido: e.target.value }); }} /></Campo>
      </div>
      <MensagemErro erro={erro} />
      {!dados ? <Carregando /> : dados.conteudo.length === 0 ? (
        <div className="cartao">
          {filtro.inicio || filtro.fim || filtro.codigoPedido ? (
            <EstadoVazio titulo="Nenhuma análise encontrada">
              Ajuste as datas ou o código do pedido. <button className="btn btn-sec" onClick={() => { setPagina(0); setFiltro({ inicio: "", fim: "", codigoPedido: "" }); }}>Limpar filtros</button>
            </EstadoVazio>
          ) : (
            <EstadoVazio titulo="Nenhuma análise ainda">
              Registre um pedido para ver o risco de atraso. <Link to="/nova">Criar a primeira análise</Link>
            </EstadoVazio>
          )}
        </div>
      ) : (
        <div className="cartao">
          <div className="tabela-wrap">
            <table>
              <thead>
                <tr><th>#</th><th>Pedido</th><th>Rota</th><th>Categoria</th><th className="num">Valor</th><th>Risco</th>{gestor && <th>Responsável</th>}<th>Criada em</th></tr>
              </thead>
              <tbody>
                {dados.conteudo.map((a) => (
                  <tr key={a.id}>
                    <td><Link to={`/analises/${a.id}`}>{a.id}</Link></td>
                    <td>{a.codigoPedido ?? <span className="sem-dado">Sem código</span>}</td>
                    <td>{a.ufVendedor} → {a.ufCliente}</td>
                    <td>{categoria(a.categoriaPrincipal)}</td>
                    <td className="num">{brl(a.valorProdutos)}</td>
                    <td>{a.ultimaPredicao ? <FaixaBadge faixa={a.ultimaPredicao.faixaRisco} /> : "—"}</td>
                    {gestor && <td>{a.responsavel.nome}</td>}
                    <td>{dataHora(a.criadoEm)}</td>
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
