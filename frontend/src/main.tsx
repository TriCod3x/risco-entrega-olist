import { StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ProvedorSessao, useSessao } from "./auth/Sessao";
import { Layout } from "./componentes/Layout";
import "./estilo.css";
import { AnaliseDetalhe } from "./paginas/AnaliseDetalhe";
import { Analises } from "./paginas/Analises";
import { Auditoria } from "./paginas/Auditoria";
import { Dashboard } from "./paginas/Dashboard";
import { Login } from "./paginas/Login";
import { NovaAnalise } from "./paginas/NovaAnalise";
import { Privacidade } from "./paginas/Privacidade";
import { Revisoes } from "./paginas/Revisoes";
import { Transparencia } from "./paginas/Transparencia";
import { Usuarios } from "./paginas/Usuarios";

/** Esconde telas no front-end. A proteção REAL é do back-end (401/403/404). */
function Protegida({ children, soGestor = false }: { children: ReactNode; soGestor?: boolean }) {
  const { usuario, gestor } = useSessao();
  const local = useLocation();
  if (!usuario) return <Navigate to="/login" replace state={{ de: local.pathname }} />;
  if (soGestor && !gestor) return <p className="alerta alerta-erro">Esta área é exclusiva do perfil gestor.</p>;
  return <>{children}</>;
}

function App() {
  const { usuario } = useSessao();
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/login" element={usuario ? <Navigate to="/nova" replace /> : <Login />} />
        <Route path="/transparencia" element={<Transparencia />} />
        <Route path="/privacidade" element={<Privacidade />} />
        <Route path="/nova" element={<Protegida><NovaAnalise /></Protegida>} />
        <Route path="/analises" element={<Protegida><Analises /></Protegida>} />
        <Route path="/analises/:id" element={<Protegida><AnaliseDetalhe /></Protegida>} />
        <Route path="/revisoes" element={<Protegida><Revisoes /></Protegida>} />
        <Route path="/auditoria" element={<Protegida soGestor><Auditoria /></Protegida>} />
        <Route path="/dashboard" element={<Protegida soGestor><Dashboard /></Protegida>} />
        <Route path="/usuarios" element={<Protegida soGestor><Usuarios /></Protegida>} />
        <Route path="*" element={<Navigate to={usuario ? "/nova" : "/login"} replace />} />
      </Route>
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ProvedorSessao>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ProvedorSessao>
  </StrictMode>,
);
