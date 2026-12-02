import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { del, get, post, put } from "../api/cliente";
import type { Analise, Faixa, Predicao, Revisao } from "../api/tipos";
import { AvisoApoioDecisao, Campo, Carregando, FaixaBadge, MensagemErro } from "../componentes/Comuns";
import { FormularioAnalise, paraValores } from "../componentes/FormularioAnalise";
import { brl, categoria, data, dataHora, FAIXA, num, PAGAMENTOS, STATUS_REVISAO } from "../util/formato";

/** Resultado de uma predição: faixa em linguagem do usuário, fatores, aviso e revisão humana. */
type Cortes = { limiar: number; corteAlto: number };

/** Cortes das faixas vindos do metadata do modelo (GET /modelo/info). undefined = carregando; null = indisponível. */
function useCortes(): Cortes | null | undefined {
  const [c, setC] = useState<Cortes | null | undefined>(undefined);
  useEffect(() => {
    get<{ limiar?: number; corte_alto?: number }>("/modelo/info")
      .then((i) => {
        const { limiar, corte_alto: corteAlto } = i;
        setC(typeof limiar === "number" && typeof corteAlto === "number" && limiar > 0 && limiar < corteAlto && corteAlto < 1
          ? { limiar, corteAlto } : null);
      })
      .catch(() => setC(null));
  }, []);
  return c;
}

const ACAO: Record<Faixa, string> = {
  ALTO: "Priorize o envio e avise o cliente com antecedência.",
  MEDIO: "Acompanhe a postagem.",
  BAIXO: "Sem ação extra necessária.",
};

/** Faixa horizontal com três zonas proporcionais aos cortes do modelo e marcador no escore. */
function Medidor({ p, cortes }: { p: Predicao; cortes: Cortes }) {
  const f = FAIXA[p.faixaRisco];
  const [pronto, setPronto] = useState(false);
  useEffect(() => {
    const t = requestAnimationFrame(() => setPronto(true));
    return () => cancelAnimationFrame(t);
  }, []);
  const pos = Math.max(0, Math.min(1, p.probabilidade)) * 100;
  const a = cortes.limiar * 100;
  const b = cortes.corteAlto * 100;
  return (
    <div
      className="medidor"
      role="img"
      aria-label={`Escore de risco ${num(p.probabilidade, 2)} em uma escala de 0 a 1: faixa ${f.rotulo}. Baixo até ${num(cortes.limiar, 3)}, médio até ${num(cortes.corteAlto, 3)}, alto acima disso.`}
    >
      <div className="medidor-pista" aria-hidden="true">
        <div className="medidor-zonas">
          <div className={`zona zona-baixo ${p.faixaRisco === "BAIXO" ? "zona-ativa" : ""}`} style={{ width: `${a}%` }}>Baixo</div>
          <div className={`zona zona-medio ${p.faixaRisco === "MEDIO" ? "zona-ativa" : ""}`} style={{ width: `${b - a}%` }}>Médio</div>
          <div className={`zona zona-alto ${p.faixaRisco === "ALTO" ? "zona-ativa" : ""}`} style={{ width: `${100 - b}%` }}>Alto</div>
        </div>
        <div className="medidor-marcador" style={{ left: `${pronto ? pos : 0}%` }}>
          <span className="medidor-valor">{num(p.probabilidade, 2)}</span>
        </div>
      </div>
      <div className="medidor-cortes" aria-hidden="true">
        <span style={{ left: "0%" }}>0</span>
        <span style={{ left: `${a}%` }}>{num(cortes.limiar, 3)}</span>
        <span style={{ left: `${b}%` }}>{num(cortes.corteAlto, 3)}</span>
        <span style={{ left: "100%" }}>1</span>
      </div>
    </div>
  );
}

export function Resultado({ p, aoSolicitarRevisao }: { p: Predicao; aoSolicitarRevisao: () => void }) {
  const f = FAIXA[p.faixaRisco];
  const cortes = useCortes();
  const revisaoAberta = p.statusRevisao === "PENDENTE" || p.statusRevisao === "EM_ANALISE";
  return (
    <section className={`cartao resultado ${f.classe}`} aria-labelledby="titulo-resultado">
      <div className="linha" style={{ justifyContent: "space-between", alignItems: "center" }}>
        <p id="titulo-resultado" className="resultado-titulo">
          <span className="resultado-icone" aria-hidden="true">{f.icone}</span> {f.titulo}
        </p>
        <FaixaBadge faixa={p.faixaRisco} />
      </div>
      <p className="resultado-acao">{ACAO[p.faixaRisco]}</p>
      {cortes === undefined ? null : cortes ? (
        <Medidor p={p} cortes={cortes} />
      ) : (
        <div className="escore" role="img" aria-label={`Escore de risco ${num(p.probabilidade, 2)} em uma escala de 0 a 1, faixa ${f.rotulo}`}>
          <div className="escore-trilho">
            <div className={`escore-preenchido ${f.classe}`} style={{ width: `${Math.max(2, Math.min(100, p.probabilidade * 100))}%` }} />
          </div>
          <div className="escore-escala"><span>0</span><strong>{num(p.probabilidade, 2)}</strong><span>1</span></div>
        </div>
      )}
      <p className="campo-dica">
        Escore de risco {num(p.probabilidade, 2)}, em escala de 0 a 1. Serve para ordenar pedidos e não é a chance exata
        de atraso. Gerado pelo modelo {p.versaoModelo} em {dataHora(p.criadoEm)}.
      </p>

      <h3>Principais fatores</h3>
      <ul className="fatores">
        {p.principaisFatores.map((x) => (
          <li key={x.fator} className="fator">
            <span className={`fator-sinal ${x.direcao === "+" ? "fator-mais" : "fator-menos"}`} aria-hidden="true">
              {x.direcao === "+" ? "+" : "−"}
            </span>
            <span>
              {x.descricao}
            </span>
            <span className={`fator-efeito ${x.direcao === "+" ? "fator-mais" : "fator-menos"}`}>
              {x.direcao === "+" ? "aumenta o risco" : "diminui o risco"}
            </span>
          </li>
        ))}
      </ul>

      <AvisoApoioDecisao />
      {p.statusRevisao ? (
        <p className="alerta alerta-info">
          Revisão humana: <strong>{STATUS_REVISAO[p.statusRevisao]}</strong>.{" "}
          {p.revisaoId && <Link to={`/revisoes?destaque=${p.revisaoId}`}>Ver revisão</Link>}
        </p>
      ) : null}
      {!revisaoAberta && (
        <button className="btn btn-sec" onClick={aoSolicitarRevisao}>
          Solicitar revisão humana
        </button>
      )}
    </section>
  );
}

function PedirRevisao({ predicao, aoFechar }: { predicao: Predicao; aoFechar: (ok: boolean) => void }) {
  const [motivo, setMotivo] = useState("");
  const [erro, setErro] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);
  return (
    <section className="cartao" aria-label="Solicitar revisão humana">
      <h2 style={{ marginTop: 0 }}>Solicitar revisão humana</h2>
      <p className="sub">
        Um gestor diferente de você vai analisar esta predição em até <strong>15 dias</strong> (LGPD, art. 20). A
        predição original fica registrada como está; a decisão da revisão é registrada à parte.
      </p>
      <Campo rotulo="Motivo" dica="Mínimo de 10 caracteres. Não inclua dados pessoais do cliente.">
        <textarea value={motivo} onChange={(e) => setMotivo(e.target.value)} maxLength={1000} />
      </Campo>
      <MensagemErro erro={erro} />
      <div className="linha" style={{ marginTop: 12 }}>
        <button
          className="btn"
          disabled={enviando || motivo.trim().length < 10}
          onClick={async () => {
            setEnviando(true);
            try {
              await post<Revisao>(`/predicoes/${predicao.id}/revisoes`, { motivo: motivo.trim() });
              aoFechar(true);
            } catch (e) {
              setErro(e);
            } finally {
              setEnviando(false);
            }
          }}
        >
          Enviar pedido de revisão
        </button>
        <button className="btn btn-sec" onClick={() => aoFechar(false)}>Cancelar</button>
      </div>
    </section>
  );
}

export function AnaliseDetalhe() {
  const { id } = useParams();
  const navegar = useNavigate();
  const nova = (useLocation().state as { nova?: boolean } | null)?.nova;
  const [a, setA] = useState<Analise | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  const [editando, setEditando] = useState(false);
  const [revisando, setRevisando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);

  const carregar = useCallback(() => {
    get<Analise>(`/analises/${id}`).then(setA).catch(setErro);
  }, [id]);
  useEffect(carregar, [carregar]);

  if (erro) return <MensagemErro erro={erro} />;
  if (!a) return <Carregando />;
  const p = a.ultimaPredicao;

  return (
    <>
      <p><Link to="/analises">Voltar às análises</Link></p>
      <h1>Análise #{a.id}{a.codigoPedido ? `, pedido ${a.codigoPedido}` : ""}</h1>
      <p className="sub">Responsável: {a.responsavel.nome}. Criada em {dataHora(a.criadoEm)}.</p>
      {nova && !aviso && <p className="alerta alerta-ok">Risco analisado. A análise foi registrada e a predição salva no histórico.</p>}
      {aviso && <p className="alerta alerta-ok">{aviso}</p>}

      {p && !revisando && <Resultado p={p} aoSolicitarRevisao={() => setRevisando(true)} />}
      {p && revisando && (
        <PedirRevisao
          predicao={p}
          aoFechar={(ok) => {
            setRevisando(false);
            if (ok) {
              setAviso("Pedido de revisão enviado. Acompanhe em Revisões.");
              carregar();
            }
          }}
        />
      )}

      <section className="cartao">
        <div className="linha" style={{ justifyContent: "space-between" }}>
          <h2 style={{ margin: 0 }}>Dados do pedido</h2>
          <div className="linha">
            <button className="btn btn-sec" onClick={() => setEditando((x) => !x)}>{editando ? "Cancelar edição" : "Editar dados"}</button>
            <button
              className="btn btn-sec"
              onClick={async () => {
                try {
                  await post(`/analises/${a.id}/predicoes`);
                  setAviso("Modelo executado de novo. A nova predição está no histórico.");
                  carregar();
                } catch (e) {
                  setErro(e);
                }
              }}
            >
              Executar modelo de novo
            </button>
            <button
              className="btn btn-perigo"
              onClick={async () => {
                if (!confirm("Excluir esta análise? Ela sai das listagens, mas o histórico fica guardado para auditoria.")) return;
                await del(`/analises/${a.id}`);
                navegar("/analises");
              }}
            >
              Excluir
            </button>
          </div>
        </div>
        {editando ? (
          <div style={{ marginTop: 16 }}>
            <p className="campo-dica">Ao salvar, o modelo roda de novo. As predições anteriores continuam no histórico com os dados antigos.</p>
            <FormularioAnalise
              inicial={paraValores(a)}
              rotuloBotao="Salvar e analisar de novo"
              aoEnviar={async (dados) => {
                setA(await put<Analise>(`/analises/${a.id}`, dados));
                setEditando(false);
                setAviso("Dados salvos e analisados de novo. A nova predição está no histórico.");
              }}
            />
          </div>
        ) : (
          <div className="grade" style={{ marginTop: 12 }}>
            <Item r="Compra" v={dataHora(a.dataCompra)} />
            <Item r="Entrega prometida" v={data(a.dataEstimadaEntrega)} />
            <Item r="Rota (vendedor → cliente)" v={`${a.ufVendedor} → ${a.ufCliente}`} />
            <Item r="Categoria" v={categoria(a.categoriaPrincipal)} />
            <Item r="Itens / vendedores" v={`${a.qtdItens} / ${a.qtdVendedores}`} />
            <Item r="Produtos / frete" v={`${brl(a.valorProdutos)} / ${brl(a.valorFrete)}`} />
            <Item r="Peso / volume" v={`${num(a.pesoTotalG, 0)} g / ${num(a.volumeTotalCm3, 0)} cm³`} />
            <Item r="Pagamento" v={`${PAGAMENTOS[a.tipoPagamento] ?? a.tipoPagamento}, ${a.parcelas}x`} />
          </div>
        )}
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Histórico de predições</h2>
        <p className="campo-dica">Cada execução do modelo gera uma linha nova; nada é sobrescrito.</p>
        <div className="tabela-wrap">
          <table>
            <thead>
              <tr><th>Quando</th><th>Faixa</th><th className="num">Escore</th><th>Modelo</th><th>Executado por</th><th>Revisão</th></tr>
            </thead>
            <tbody>
              {a.historico?.length === 0 && <tr><td colSpan={6}>Nenhuma predição no histórico.</td></tr>}
              {a.historico?.map((h) => (
                <tr key={h.id}>
                  <td>{dataHora(h.criadoEm)}</td>
                  <td><FaixaBadge faixa={h.faixaRisco} /></td>
                  <td className="num">{num(h.probabilidade, 2)}</td>
                  <td>{h.versaoModelo}</td>
                  <td>{h.usuario.nome}</td>
                  <td>{h.statusRevisao ? STATUS_REVISAO[h.statusRevisao] : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Item({ r, v }: { r: string; v: string }) {
  return (
    <div>
      <div className="campo-rotulo">{r}</div>
      <div>{v}</div>
    </div>
  );
}
