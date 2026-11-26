import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { post, salvarSessao, sessaoAtual } from "../api/cliente";
import type { Tokens, Usuario } from "../api/tipos";

interface Contexto {
  usuario: Usuario | null;
  gestor: boolean;
  entrar: (email: string, senha: string) => Promise<void>;
  sair: () => Promise<void>;
}

const Ctx = createContext<Contexto | null>(null);

export function ProvedorSessao({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(() => sessaoAtual()?.usuario ?? null);

  useEffect(() => {
    const atualizar = () => setUsuario(sessaoAtual()?.usuario ?? null);
    window.addEventListener("sessao-mudou", atualizar);
    return () => window.removeEventListener("sessao-mudou", atualizar);
  }, []);

  async function entrar(email: string, senha: string) {
    const t = await post<Tokens>("/auth/login", { email, senha });
    salvarSessao(t);
  }

  async function sair() {
    const s = sessaoAtual();
    try {
      if (s) await post("/auth/logout", { refreshToken: s.refreshToken });
    } catch {
      /* mesmo se falhar, encerra localmente */
    }
    salvarSessao(null);
  }

  return (
    <Ctx.Provider value={{ usuario, gestor: usuario?.papel === "GESTOR", entrar, sair }}>{children}</Ctx.Provider>
  );
}

export function useSessao() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useSessao fora do ProvedorSessao");
  return c;
}
