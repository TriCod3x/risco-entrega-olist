import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useSessao } from "../auth/Sessao";

export function Layout() {
  const { usuario, gestor, sair } = useSessao();
  const navegar = useNavigate();

  return (
    <div className="app">
      <header className="topo">
        <div className="topo-marca">
          <span className="logo" aria-hidden="true">◆</span>
          <span>Risco de Entrega</span>
        </div>
        <nav className="menu" aria-label="Principal">
          {usuario && (
            <>
              <NavLink to="/nova">Nova análise</NavLink>
              <NavLink to="/analises">{gestor ? "Análises" : "Minhas análises"}</NavLink>
              <NavLink to="/revisoes">Revisões</NavLink>
              {gestor && <NavLink to="/auditoria">Auditoria</NavLink>}
              {gestor && <NavLink to="/dashboard">Dashboard</NavLink>}
              {gestor && <NavLink to="/usuarios">Usuários</NavLink>}
            </>
          )}
          <NavLink to="/transparencia">Sobre o modelo</NavLink>
          <NavLink to="/privacidade">Privacidade</NavLink>
        </nav>
        {usuario ? (
          <div className="topo-usuario">
            <span>
              {usuario.nome} <small className="papel">{usuario.papel === "GESTOR" ? "Gestor" : "Operador"}</small>
            </span>
            <button
              className="btn btn-sec"
              onClick={async () => {
                await sair();
                navegar("/login");
              }}
            >
              Sair
            </button>
          </div>
        ) : (
          <NavLink to="/login" className="btn">Entrar</NavLink>
        )}
      </header>
      <main className="conteudo">
        <Outlet />
      </main>
      <footer className="rodape">
        Dados: Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0) · Trabalho Final Integrado UNIFSA ·
        sistema de apoio à decisão
      </footer>
    </div>
  );
}
