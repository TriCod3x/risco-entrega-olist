import type { Faixa, StatusRevisao } from "../api/tipos";

/** Textos em linguagem do usuário (o back-end usa códigos). */

export const UFS = ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR",
  "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"];

export const PAGAMENTOS: Record<string, string> = {
  credit_card: "Cartão de crédito",
  boleto: "Boleto",
  voucher: "Voucher",
  debit_card: "Cartão de débito",
};

export const FAIXA: Record<Faixa, { rotulo: string; titulo: string; icone: string; classe: string }> = {
  BAIXO: { rotulo: "Baixo", titulo: "Baixo risco de atraso", icone: "✓", classe: "faixa-baixo" },
  MEDIO: { rotulo: "Médio", titulo: "Risco médio de atraso", icone: "!", classe: "faixa-medio" },
  ALTO: { rotulo: "Alto", titulo: "Alto risco de atraso", icone: "▲", classe: "faixa-alto" },
};

export const STATUS_REVISAO: Record<StatusRevisao, string> = {
  PENDENTE: "Pendente",
  EM_ANALISE: "Em análise",
  CONCLUIDA: "Concluída",
};

export const categoria = (c: string) => c.replaceAll("_", " ");

export const dataHora = (iso?: string) => (iso ? new Date(iso).toLocaleString("pt-BR") : "—");
export const data = (iso?: string) => (iso ? new Date(iso.length === 10 ? `${iso}T00:00:00` : iso).toLocaleDateString("pt-BR") : "—");
export const brl = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const num = (v: number, casas = 2) => v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
export const pct = (v: number, casas = 1) => `${(100 * v).toLocaleString("pt-BR", { maximumFractionDigits: casas })}%`;

/** Data/hora local no formato que o <input type="datetime-local"> usa. */
export function agoraLocal() {
  const d = new Date();
  d.setSeconds(0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export function somarDias(isoData: string, dias: number) {
  const d = new Date(`${isoData.slice(0, 10)}T00:00:00`);
  d.setDate(d.getDate() + dias);
  return d.toISOString().slice(0, 10);
}
