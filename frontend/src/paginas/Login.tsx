import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useSessao } from "../auth/Sessao";
import { Campo, MensagemErro } from "../componentes/Comuns";

export function Login() {
  const { entrar } = useSessao();
  const navegar = useNavigate();
  const destino = (useLocation().state as { de?: string } | null)?.de ?? "/nova";
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(email.trim(), senha);
      navegar(destino, { replace: true });
    } catch (err) {
      setErro(err);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="login cartao">
      <h1>Entrar</h1>
      <p className="sub">Equipe de atendimento e logística (operador) ou gestor/auditor.</p>
      <form onSubmit={enviar} className="grade" style={{ gridTemplateColumns: "1fr" }}>
        <Campo rotulo="E-mail">
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Campo>
        <Campo rotulo="Senha">
          <input type="password" autoComplete="current-password" required value={senha} onChange={(e) => setSenha(e.target.value)} />
        </Campo>
        <MensagemErro erro={erro} />
        <button className="btn" disabled={enviando}>{enviando ? "Entrando…" : "Entrar"}</button>
      </form>
      <p className="campo-dica" style={{ marginTop: 16 }}>
        Usuários de teste estão documentados no <code>.env.example</code> do repositório.
      </p>
    </div>
  );
}
