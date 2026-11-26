import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, del, get, post, put } from "../api/cliente";
import type { Pagina, Papel, Usuario } from "../api/tipos";
import { useSessao } from "../auth/Sessao";
import { Campo, Carregando, MensagemErro } from "../componentes/Comuns";
import { dataHora } from "../util/formato";

export function Usuarios() {
  const { usuario: eu } = useSessao();
  const [lista, setLista] = useState<Usuario[] | null>(null);
  const [erro, setErro] = useState<unknown>(null);
  const [novo, setNovo] = useState({ nome: "", email: "", senha: "", papel: "OPERADOR" as Papel });
  const [erroNovo, setErroNovo] = useState<unknown>(null);

  const carregar = useCallback(() => {
    get<Pagina<Usuario>>("/usuarios?size=200").then((p) => setLista(p.conteudo)).catch(setErro);
  }, []);
  useEffect(carregar, [carregar]);

  async function criar(e: FormEvent) {
    e.preventDefault();
    setErroNovo(null);
    try {
      await post("/usuarios", novo);
      setNovo({ nome: "", email: "", senha: "", papel: "OPERADOR" });
      carregar();
    } catch (err) {
      setErroNovo(err);
    }
  }

  async function alternar(u: Usuario, mudanca: Partial<Usuario>) {
    try {
      if (mudanca.ativo === false) await del(`/usuarios/${u.id}`);
      else await put(`/usuarios/${u.id}`, { nome: u.nome, papel: mudanca.papel ?? u.papel, ativo: mudanca.ativo ?? u.ativo });
      carregar();
    } catch (err) {
      setErro(err);
    }
  }

  const erroCampo = (c: string) => (erroNovo instanceof ApiError ? erroNovo.doCampo(c) : undefined);

  return (
    <>
      <h1>Usuários</h1>
      <p className="sub">Gestão de acesso. Usuários não são apagados: são desativados (o histórico continua íntegro).</p>
      <form className="cartao" onSubmit={criar}>
        <h2 style={{ marginTop: 0 }}>Novo usuário</h2>
        <div className="grade">
          <Campo rotulo="Nome" erro={erroCampo("nome")}><input required value={novo.nome} onChange={(e) => setNovo({ ...novo, nome: e.target.value })} /></Campo>
          <Campo rotulo="E-mail" erro={erroCampo("email")}><input type="email" required value={novo.email} onChange={(e) => setNovo({ ...novo, email: e.target.value })} /></Campo>
          <Campo rotulo="Senha inicial" erro={erroCampo("senha")} dica="8+ caracteres, com letras e números">
            <input type="password" required value={novo.senha} onChange={(e) => setNovo({ ...novo, senha: e.target.value })} autoComplete="new-password" />
          </Campo>
          <Campo rotulo="Perfil">
            <select value={novo.papel} onChange={(e) => setNovo({ ...novo, papel: e.target.value as Papel })}>
              <option value="OPERADOR">Operador</option><option value="GESTOR">Gestor</option>
            </select>
          </Campo>
        </div>
        <MensagemErro erro={erroNovo} />
        <button className="btn" style={{ marginTop: 12 }}>Criar usuário</button>
      </form>
      <MensagemErro erro={erro} />
      {!lista ? <Carregando /> : (
        <div className="cartao tabela-wrap">
          <table>
            <thead><tr><th>Nome</th><th>E-mail</th><th>Perfil</th><th>Situação</th><th>Criado em</th><th /></tr></thead>
            <tbody>
              {lista.map((u) => (
                <tr key={u.id}>
                  <td>{u.nome}</td><td>{u.email}</td>
                  <td>{u.papel === "GESTOR" ? "Gestor" : "Operador"}</td>
                  <td>{u.ativo ? "Ativo" : "Inativo"}</td>
                  <td>{dataHora(u.criadoEm)}</td>
                  <td>
                    {u.id !== eu?.id && (
                      <div className="linha">
                        <button className="btn btn-sec" onClick={() => alternar(u, { papel: u.papel === "GESTOR" ? "OPERADOR" : "GESTOR" })}>
                          Tornar {u.papel === "GESTOR" ? "operador" : "gestor"}
                        </button>
                        {u.ativo
                          ? <button className="btn btn-perigo" onClick={() => alternar(u, { ativo: false })}>Desativar</button>
                          : <button className="btn btn-sec" onClick={() => alternar(u, { ativo: true })}>Reativar</button>}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
