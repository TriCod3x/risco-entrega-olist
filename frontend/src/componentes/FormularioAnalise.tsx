import { useEffect, useMemo, useState, type FormEvent } from "react";
import { ApiError, get } from "../api/cliente";
import type { AnaliseEntrada, SchemaModelo } from "../api/tipos";
import { agoraLocal, categoria, PAGAMENTOS, somarDias, UFS } from "../util/formato";
import { Campo, Carregando, MensagemErro } from "./Comuns";

type Valores = Record<keyof AnaliseEntrada, string>;

const VAZIO: Valores = {
  codigoPedido: "", dataCompra: agoraLocal(), dataEstimadaEntrega: somarDias(agoraLocal(), 20),
  ufCliente: "", ufVendedor: "", categoriaPrincipal: "", qtdItens: "1", qtdVendedores: "1",
  valorProdutos: "", valorFrete: "", pesoTotalG: "", volumeTotalCm3: "", tipoPagamento: "credit_card", parcelas: "1",
};

/**
 * Validação no navegador = as MESMAS regras do back-end (docs/governanca.md §7.1), só para dar
 * retorno rápido. Quem garante é o servidor: se algo passar daqui, o back-end devolve 400/422 e
 * mostramos o erro no campo certo.
 */
function validar(v: Valores): Partial<Record<keyof Valores, string>> {
  const e: Partial<Record<keyof Valores, string>> = {};
  const n = (k: keyof Valores) => Number(v[k]);
  const obrig: (keyof Valores)[] = ["dataCompra", "dataEstimadaEntrega", "ufCliente", "ufVendedor", "categoriaPrincipal",
    "qtdItens", "qtdVendedores", "valorProdutos", "valorFrete", "pesoTotalG", "volumeTotalCm3", "tipoPagamento", "parcelas"];
  obrig.forEach((k) => { if (!v[k]) e[k] = "obrigatório"; });
  if (v.codigoPedido && !/^[A-Za-z0-9-]{1,40}$/.test(v.codigoPedido)) e.codigoPedido = "use letras, números e hífen (até 40)";
  if (v.dataCompra && new Date(v.dataCompra) > new Date()) e.dataCompra = "não pode estar no futuro (TEM-02)";
  if (v.dataCompra && v.dataEstimadaEntrega) {
    const dias = (new Date(`${v.dataEstimadaEntrega}T00:00:00`).getTime() - new Date(v.dataCompra).getTime()) / 86400000;
    if (dias <= 0) e.dataEstimadaEntrega = "deve ser posterior à compra (CON-01)";
    else if (dias < 1 || dias > 180) e.dataEstimadaEntrega = "prazo deve ficar entre 1 e 180 dias (CON-02)";
  }
  if (v.qtdItens && (n("qtdItens") < 1 || n("qtdItens") > 50 || !Number.isInteger(n("qtdItens")))) e.qtdItens = "inteiro de 1 a 50";
  if (v.qtdVendedores && (n("qtdVendedores") < 1 || !Number.isInteger(n("qtdVendedores")))) e.qtdVendedores = "inteiro ≥ 1";
  else if (v.qtdVendedores && n("qtdVendedores") > n("qtdItens")) e.qtdVendedores = "não pode passar da qtd. de itens (CON-03)";
  if (v.valorProdutos && (n("valorProdutos") <= 0 || n("valorProdutos") > 50000)) e.valorProdutos = "maior que 0 e até 50.000";
  if (v.valorFrete && (n("valorFrete") < 0 || n("valorFrete") > 5000)) e.valorFrete = "de 0 a 5.000";
  if (v.pesoTotalG && (n("pesoTotalG") <= 0 || n("pesoTotalG") > 500000)) e.pesoTotalG = "maior que 0 e até 500.000 g";
  if (v.volumeTotalCm3 && (n("volumeTotalCm3") <= 0 || n("volumeTotalCm3") > 10000000)) e.volumeTotalCm3 = "maior que 0 e até 10.000.000 cm³";
  (["valorProdutos", "valorFrete", "pesoTotalG", "volumeTotalCm3"] as const).forEach((k) => {
    if (!e[k] && /\.\d{3,}$/.test(v[k])) e[k] = "use no máximo 2 casas decimais";
  });
  if (v.parcelas && (n("parcelas") < 1 || n("parcelas") > 24 || !Number.isInteger(n("parcelas")))) e.parcelas = "inteiro de 1 a 24";
  else if (n("parcelas") > 1 && v.tipoPagamento !== "credit_card") e.parcelas = "parcelamento só no cartão de crédito (CON-04)";
  return e;
}

export function paraValores(a: AnaliseEntrada): Valores {
  return Object.fromEntries(Object.entries({ ...VAZIO, ...a }).map(([k, x]) => [k, x == null ? "" : String(x)])) as Valores;
}

export function FormularioAnalise({ inicial, rotuloBotao, aoEnviar, exemplos = false }: {
  inicial?: Valores;
  /** Mostra os botões de exemplo (só preenchem o formulário, não enviam). */
  exemplos?: boolean;
  rotuloBotao: string;
  aoEnviar: (dados: AnaliseEntrada) => Promise<void>;
}) {
  const [v, setV] = useState<Valores>(inicial ?? VAZIO);
  const [tocado, setTocado] = useState(false);
  const [erroServidor, setErroServidor] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);
  const [schema, setSchema] = useState<SchemaModelo | null>(null);
  const [erroSchema, setErroSchema] = useState<unknown>(null);

  useEffect(() => {
    get<SchemaModelo>("/modelo/schema").then(setSchema).catch(setErroSchema);
  }, []);

  const erros = useMemo(() => validar(v), [v]);
  const categorias = schema?.campos.categoria_principal?.valores ?? [];
  const ufs = schema?.campos.uf_cliente?.valores ?? UFS;
  const pagamentos = schema?.campos.tipo_pagamento?.valores ?? Object.keys(PAGAMENTOS);

  const set = (k: keyof Valores) => (e: { target: { value: string } }) => setV((x) => ({ ...x, [k]: e.target.value }));
  const erroDe = (k: keyof Valores) =>
    (tocado && erros[k]) || (erroServidor instanceof ApiError ? erroServidor.doCampo(k) : undefined) || undefined;

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setTocado(true);
    setErroServidor(null);
    if (Object.keys(erros).length) return;
    setEnviando(true);
    try {
      await aoEnviar({
        codigoPedido: v.codigoPedido || undefined,
        dataCompra: v.dataCompra.length === 16 ? `${v.dataCompra}:00` : v.dataCompra,
        dataEstimadaEntrega: v.dataEstimadaEntrega,
        ufCliente: v.ufCliente, ufVendedor: v.ufVendedor, categoriaPrincipal: v.categoriaPrincipal,
        qtdItens: Number(v.qtdItens), qtdVendedores: Number(v.qtdVendedores),
        valorProdutos: Number(v.valorProdutos), valorFrete: Number(v.valorFrete),
        pesoTotalG: Number(v.pesoTotalG), volumeTotalCm3: Number(v.volumeTotalCm3),
        tipoPagamento: v.tipoPagamento, parcelas: Number(v.parcelas),
      });
    } catch (err) {
      setErroServidor(err);
    } finally {
      setEnviando(false);
    }
  }

  /** Preenche o formulário com um cenário de demonstração. Não envia nada. */
  function preencher(tipo: "longa" | "local") {
    const compra = agoraLocal();
    const cat = categorias.includes("informatica_acessorios") ? "informatica_acessorios" : (categorias[0] ?? "");
    const base = { ...VAZIO, dataCompra: compra, categoriaPrincipal: cat, qtdItens: "1", qtdVendedores: "1" };
    setErroServidor(null);
    setTocado(false);
    setV(tipo === "longa"
      ? { ...base, dataEstimadaEntrega: somarDias(compra, 10), ufVendedor: "SP", ufCliente: "AL", tipoPagamento: "boleto",
          parcelas: "1", valorProdutos: "350.00", valorFrete: "78.50", pesoTotalG: "4500", volumeTotalCm3: "18000" }
      : { ...base, dataEstimadaEntrega: somarDias(compra, 30), ufVendedor: "SP", ufCliente: "SP", tipoPagamento: "credit_card",
          parcelas: "3", valorProdutos: "120.00", valorFrete: "15.90", pesoTotalG: "800", volumeTotalCm3: "3000" });
  }

  if (erroSchema) return <MensagemErro erro={erroSchema} />;
  if (!schema) return <Carregando texto="Carregando valores válidos do modelo…" />;

  return (
    <form onSubmit={enviar} noValidate>
      {exemplos && (
        <div className="exemplos" role="group" aria-label="Exemplos para demonstração">
          <span className="campo-dica">Demonstração (só preenche, não envia):</span>
          <button type="button" className="btn btn-sec" onClick={() => preencher("longa")}>Preencher exemplo: rota longa</button>
          <button type="button" className="btn btn-sec" onClick={() => preencher("local")}>Preencher exemplo: rota local</button>
        </div>
      )}
      <fieldset>
        <legend>Pedido</legend>
        <div className="grade">
          <Campo rotulo="Código do pedido (opcional)" erro={erroDe("codigoPedido")} dica="Código interno, sem dados pessoais">
            <input value={v.codigoPedido} onChange={set("codigoPedido")} maxLength={40} placeholder="ex.: PED-2026-0001" />
          </Campo>
          <Campo rotulo="Data e hora da compra" erro={erroDe("dataCompra")}>
            <input type="datetime-local" value={v.dataCompra} onChange={set("dataCompra")} />
          </Campo>
          <Campo rotulo="Entrega prometida ao cliente" erro={erroDe("dataEstimadaEntrega")} dica="Data mostrada no checkout">
            <input type="date" value={v.dataEstimadaEntrega} onChange={set("dataEstimadaEntrega")} />
          </Campo>
        </div>
      </fieldset>

      <fieldset>
        <legend>Origem e destino</legend>
        <div className="grade">
          <Campo rotulo="UF do cliente" erro={erroDe("ufCliente")} dica="Só a UF: não pedimos CEP nem endereço">
            <select value={v.ufCliente} onChange={set("ufCliente")}>
              <option value="">Selecione…</option>
              {ufs.map((u) => <option key={u}>{u}</option>)}
            </select>
          </Campo>
          <Campo rotulo="UF do vendedor" erro={erroDe("ufVendedor")} dica="Vendedor do item mais caro">
            <select value={v.ufVendedor} onChange={set("ufVendedor")}>
              <option value="">Selecione…</option>
              {ufs.map((u) => <option key={u}>{u}</option>)}
            </select>
          </Campo>
        </div>
      </fieldset>

      <fieldset>
        <legend>Itens</legend>
        <div className="grade">
          <Campo rotulo="Categoria principal" erro={erroDe("categoriaPrincipal")} dica="Categoria do item mais caro">
            <select value={v.categoriaPrincipal} onChange={set("categoriaPrincipal")}>
              <option value="">Selecione…</option>
              {categorias.map((c) => <option key={c} value={c}>{categoria(c)}</option>)}
            </select>
          </Campo>
          <Campo rotulo="Quantidade de itens" erro={erroDe("qtdItens")}>
            <input type="number" min={1} max={50} step={1} placeholder="ex.: 2 (un.)" value={v.qtdItens} onChange={set("qtdItens")} />
          </Campo>
          <Campo rotulo="Vendedores diferentes" erro={erroDe("qtdVendedores")}>
            <input type="number" min={1} max={50} step={1} placeholder="ex.: 1 (un.)" value={v.qtdVendedores} onChange={set("qtdVendedores")} />
          </Campo>
          <Campo rotulo="Peso total (g)" erro={erroDe("pesoTotalG")}>
            <input type="number" min={1} step="any" placeholder="ex.: 1500 (g)" value={v.pesoTotalG} onChange={set("pesoTotalG")} />
          </Campo>
          <Campo rotulo="Volume total (cm³)" erro={erroDe("volumeTotalCm3")} dica="comprimento × altura × largura, somado">
            <input type="number" min={1} step="any" placeholder="ex.: 8000 (cm³)" value={v.volumeTotalCm3} onChange={set("volumeTotalCm3")} />
          </Campo>
        </div>
      </fieldset>

      <fieldset>
        <legend>Valores e pagamento</legend>
        <div className="grade">
          <Campo rotulo="Valor dos produtos (R$)" erro={erroDe("valorProdutos")}>
            <input type="number" min={0.01} step="0.01" placeholder="ex.: 199,90 (R$)" value={v.valorProdutos} onChange={set("valorProdutos")} />
          </Campo>
          <Campo rotulo="Valor do frete (R$)" erro={erroDe("valorFrete")}>
            <input type="number" min={0} step="0.01" placeholder="ex.: 24,50 (R$)" value={v.valorFrete} onChange={set("valorFrete")} />
          </Campo>
          <Campo rotulo="Meio de pagamento" erro={erroDe("tipoPagamento")}>
            <select value={v.tipoPagamento} onChange={set("tipoPagamento")}>
              {pagamentos.map((p) => <option key={p} value={p}>{PAGAMENTOS[p] ?? p}</option>)}
            </select>
          </Campo>
          <Campo rotulo="Parcelas" erro={erroDe("parcelas")} dica={v.tipoPagamento !== "credit_card" ? "Só cartão de crédito parcela" : "1 a 24"}>
            <input type="number" min={1} max={24} step={1} placeholder="ex.: 1" value={v.parcelas} onChange={set("parcelas")} />
          </Campo>
        </div>
      </fieldset>

      {tocado && Object.keys(erros).length > 0 && (
        <p className="alerta alerta-erro" role="alert">Corrija os campos destacados antes de enviar.</p>
      )}
      <MensagemErro erro={erroServidor} />
      <div className="barra-acao">
        <span className="campo-dica">
          {tocado && Object.keys(erros).length > 0
            ? `${Object.keys(erros).length} campo(s) com problema`
            : "Todos os campos são obrigatórios, exceto o código do pedido."}
        </span>
        <button className="btn" disabled={enviando} aria-busy={enviando}>
          {enviando && <span className="spinner" aria-hidden="true" />}
          {enviando ? "Analisando…" : rotuloBotao}
        </button>
      </div>
    </form>
  );
}
