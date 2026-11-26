import type { ErroApi, Tokens } from "./tipos";

/**
 * Cliente HTTP do front-end. Fala SÓ com o back-end (/api), nunca com o model-service nem com o
 * banco. Envia o JWT em "Authorization: Bearer" e, se o token expirou (401), tenta UMA renovação
 * com o refresh token antes de mandar o usuário de volta ao login.
 *
 * Onde o token fica: sessionStorage (some ao fechar a aba). É um meio-termo simples para o
 * trabalho: não persiste entre sessões como o localStorage. Num produto real, o refresh token
 * iria num cookie HttpOnly para ficar fora do alcance de scripts (proteção contra XSS).
 */

const CHAVE = "olist-risco-sessao";

export class ApiError extends Error {
  constructor(public readonly corpo: ErroApi) {
    super(corpo.mensagem);
  }
  get status() {
    return this.corpo.status;
  }
  /** Mensagem de um campo específico (para mostrar ao lado do input). */
  doCampo(campo: string) {
    return this.corpo.campos?.filter((c) => c.campo === campo).map((c) => c.mensagem).join("; ");
  }
}

export function sessaoAtual(): Tokens | null {
  try {
    const s = sessionStorage.getItem(CHAVE);
    return s ? (JSON.parse(s) as Tokens) : null;
  } catch {
    return null;
  }
}

export function salvarSessao(t: Tokens | null) {
  try {
    if (t) sessionStorage.setItem(CHAVE, JSON.stringify(t));
    else sessionStorage.removeItem(CHAVE);
  } catch {
    /* navegação privada sem storage: segue só em memória */
  }
  window.dispatchEvent(new Event("sessao-mudou"));
}

async function lerErro(r: Response): Promise<ApiError> {
  try {
    const corpo = (await r.json()) as ErroApi;
    return new ApiError({ ...corpo, campos: corpo.campos ?? [] });
  } catch {
    return new ApiError({ timestamp: new Date().toISOString(), status: r.status, erro: r.statusText, mensagem: `Erro ${r.status}`, campos: [] });
  }
}

let renovando: Promise<boolean> | null = null;

async function renovar(): Promise<boolean> {
  const s = sessaoAtual();
  if (!s) return false;
  renovando ??= fetch("/api/auth/refresh", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refreshToken: s.refreshToken }),
  })
    .then(async (r) => {
      if (!r.ok) return false;
      salvarSessao((await r.json()) as Tokens);
      return true;
    })
    .finally(() => (renovando = null));
  return renovando;
}

export async function requisicao(caminho: string, opcoes: RequestInit = {}, tentarRenovar = true): Promise<Response> {
  const s = sessaoAtual();
  const headers = new Headers(opcoes.headers);
  if (opcoes.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (s) headers.set("Authorization", `Bearer ${s.accessToken}`);
  const r = await fetch(`/api${caminho}`, { ...opcoes, headers });
  if (r.status === 401 && s && tentarRenovar && !caminho.startsWith("/auth/")) {
    if (await renovar()) return requisicao(caminho, opcoes, false);
    salvarSessao(null);
  }
  if (!r.ok) throw await lerErro(r);
  return r;
}

export async function api<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const r = await requisicao(caminho, opcoes);
  if (r.status === 204) return undefined as T;
  return (await r.json()) as T;
}

export const get = <T,>(c: string) => api<T>(c);
export const post = <T,>(c: string, corpo?: unknown) => api<T>(c, { method: "POST", body: corpo === undefined ? undefined : JSON.stringify(corpo) });
export const put = <T,>(c: string, corpo: unknown) => api<T>(c, { method: "PUT", body: JSON.stringify(corpo) });
export const patch = <T,>(c: string, corpo: unknown) => api<T>(c, { method: "PATCH", body: JSON.stringify(corpo) });
export const del = (c: string) => api<void>(c, { method: "DELETE" });

/** Monta "?a=1&b=2" ignorando vazios. */
export function query(params: Record<string, string | number | boolean | undefined | null>) {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") q.set(k, String(v));
  });
  const s = q.toString();
  return s ? `?${s}` : "";
}
