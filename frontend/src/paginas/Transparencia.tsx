import { useEffect, useState } from "react";
import { get } from "../api/cliente";
import type { Faixa } from "../api/tipos";
import { Carregando, FaixaBadge, MensagemErro } from "../componentes/Comuns";
import { data, pct } from "../util/formato";

interface Publico {
  versao_modelo: string;
  data_treino: string;
  periodo_treino: [string, string];
  periodo_teste: [string, string];
  n_treino: number;
  n_teste: number;
  metricas_teste: { pr_auc: number; recall: number; precisao: number; taxa_base: number; pct_sinalizados: number };
  metricas_teste_dummy: { pr_auc: number };
  faixas: { faixa: string; mensagem: string }[];
  faixas_teste: { faixa: string; pct_pedidos: number; taxa_real: number; pct_dos_atrasos: number; lift: number }[];
}

const CAMPOS = [
  ["Data da compra e data de entrega prometida", "formam o prazo prometido em dias"],
  ["UF do cliente e UF do vendedor", "distância e região: o fator logístico mais forte"],
  ["Categoria do item principal", "produtos diferentes têm logística diferente"],
  ["Quantidade de itens e de vendedores", "mais volumes e mais remetentes para coordenar"],
  ["Valor dos produtos e do frete", "o frete reflete distância e peso"],
  ["Peso e volume", "definem o tipo de transporte"],
  ["Meio de pagamento e parcelas", "o boleto atrasa a aprovação e o envio"],
];

/** Model card em versão para o usuário (linguagem simples). Números vindos da API. */
export function Transparencia() {
  const [m, setM] = useState<Publico | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  useEffect(() => {
    get<Publico>("/publico/modelo").then(setM).catch(setErro);
  }, []);

  return (
    <>
      <h1>Sobre o modelo</h1>
      <p className="sub">Como o sistema estima o risco de atraso, com quais dados, quão bem funciona e onde ele erra.</p>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>O que ele faz</h2>
        <p>
          No momento da compra, estima o risco de o pedido ser entregue <strong>depois da data prometida ao cliente</strong> e
          mostra uma faixa: <FaixaBadge faixa="BAIXO" />, <FaixaBadge faixa="MEDIO" /> ou <FaixaBadge faixa="ALTO" />. A
          logística usa a faixa para priorizar envios, e o atendimento para avisar o cliente antes de ele reclamar.
        </p>
        <p className="alerta alerta-info">
          <strong>É apoio à decisão.</strong> Quem decide é uma pessoa. Qualquer resultado pode ser revisto por um gestor
          a pedido (LGPD, art. 20).
        </p>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Dados que o modelo usa</h2>
        <div className="tabela-wrap">
          <table>
            <thead><tr><th>Informação do pedido</th><th>Por que importa</th></tr></thead>
            <tbody>{CAMPOS.map(([c, p]) => <tr key={c}><td>{c}</td><td>{p}</td></tr>)}</tbody>
          </table>
        </div>
        <p>
          <strong>O modelo não usa:</strong> nome, CPF, endereço, CEP, cidade ou coordenadas do cliente; avaliações e
          comentários; nada que só se sabe depois da compra (como a data real de entrega). Mês e dia da semana também
          ficaram de fora, porque faziam o modelo "decorar" meses específicos do passado.
        </p>
      </section>

      {erro ? <MensagemErro erro={erro} /> : !m ? <Carregando /> : (
        <section className="cartao">
          <h2 style={{ marginTop: 0 }}>Quão bem funciona</h2>
          <p>
            Treinado com {m.n_treino.toLocaleString("pt-BR")} pedidos de {data(m.periodo_treino[0])} a {data(m.periodo_treino[1])} e
            avaliado em {m.n_teste.toLocaleString("pt-BR")} pedidos <strong>posteriores</strong> ({data(m.periodo_teste[0])} a{" "}
            {data(m.periodo_teste[1])}), que ele nunca tinha visto. Nesse período, {pct(m.metricas_teste.taxa_base)} dos pedidos atrasaram.
          </p>
          <div className="tabela-wrap">
            <table>
              <thead><tr><th>Faixa</th><th className="num">% dos pedidos</th><th className="num">Atrasaram de fato</th><th className="num">Parcela de todos os atrasos</th></tr></thead>
              <tbody>
                {m.faixas_teste.map((f) => (
                  <tr key={f.faixa}>
                    <td><FaixaBadge faixa={f.faixa.toUpperCase() as Faixa} /></td>
                    <td className="num">{pct(f.pct_pedidos)}</td>
                    <td className="num">{pct(f.taxa_real)}</td>
                    <td className="num">{pct(f.pct_dos_atrasos)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Em palavras simples: pedidos da faixa alta atrasaram bem mais que a média, e os da faixa baixa bem menos. Somadas,
            as faixas média e alta reuniram {pct(m.metricas_teste.recall)} dos atrasos. Em compensação, a maioria dos pedidos
            sinalizados chegou no prazo, porque o atraso depende muito do que acontece depois da compra.
          </p>
          <h3>Limitações</h3>
          <ul>
            <li>O <strong>escore</strong> serve para ordenar pedidos; ele não é a chance exata de atraso.</li>
            <li>Eventos depois da compra (greves, transportadora, picos de venda) o modelo não vê.</li>
            <li>O desempenho muda de um mês para outro: em agosto/2018, último mês da avaliação, ele não foi melhor que o acaso. Precisa ser monitorado e retreinado.</li>
            <li>Rotas longas (Norte e Nordeste) são sinalizadas com mais frequência, inclusive quando chegam no prazo.</li>
            <li>Treinado com dados de 2017–2018 de um marketplace. Em outros contextos, precisa ser retreinado e reavaliado.</li>
          </ul>
          <p className="campo-dica">Versão {m.versao_modelo} · treinado em {data(m.data_treino)} · model card completo em docs/model_card.md.</p>
        </section>
      )}
    </>
  );
}
