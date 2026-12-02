import { useNavigate } from "react-router-dom";
import { post } from "../api/cliente";
import type { Analise } from "../api/tipos";
import { FormularioAnalise } from "../componentes/FormularioAnalise";

export function NovaAnalise() {
  const navegar = useNavigate();
  return (
    <>
      <h1>Nova análise</h1>
      <p className="sub">
        Informe os dados do pedido <strong>no momento da compra</strong>. O sistema estima o risco de a entrega
        atrasar em relação à data prometida ao cliente.
      </p>
      <div className="cartao">
        <FormularioAnalise
          rotuloBotao="Analisar risco"
          exemplos
          aoEnviar={async (dados) => {
            const a = await post<Analise>("/analises", dados);
            navegar(`/analises/${a.id}`, { state: { nova: true } });
          }}
        />
      </div>
    </>
  );
}
