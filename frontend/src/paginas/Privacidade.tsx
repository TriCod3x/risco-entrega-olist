/** Aviso de privacidade (resumo das práticas de LGPD do sistema). */
export function Privacidade() {
  return (
    <>
      <h1>Privacidade</h1>
      <p className="sub">Quais dados o sistema coleta, para quê, por quanto tempo guarda e quem acessa.</p>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Finalidade</h2>
        <p>
          Estimar o risco de atraso de um pedido para que a logística priorize o envio e o atendimento avise o cliente.
          Os dados não são usados para avaliar clientes, alterar preços ou negar atendimento.
        </p>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>O que coletamos</h2>
        <div className="tabela-wrap">
          <table>
            <thead><tr><th>Dado</th><th>Para quê</th><th>Guardado por</th></tr></thead>
            <tbody>
              <tr>
                <td>Dados do pedido: datas da compra e prometida, UF do cliente e do vendedor, categoria, quantidades, valores, peso, volume e pagamento</td>
                <td>Calcular o risco e manter o histórico das decisões</td>
                <td>5 anos (prazo de defesa do consumidor, CDC art. 27)</td>
              </tr>
              <tr>
                <td>Resultado de cada análise (escore, faixa, fatores, versão do modelo)</td>
                <td>Histórico imutável, auditoria e revisão humana</td>
                <td>5 anos</td>
              </tr>
              <tr>
                <td>Pedidos de revisão (motivo e decisão)</td>
                <td>Garantir o direito de revisão (LGPD art. 20)</td>
                <td>5 anos</td>
              </tr>
              <tr>
                <td>Nome, e-mail e perfil de quem usa o sistema; registros de acesso (ação, data e IP)</td>
                <td>Autenticação, controle de acesso e segurança</td>
                <td>Contas: enquanto houver vínculo + 6 meses. Logs: no mínimo 6 meses (Marco Civil, art. 15)</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          Os prazos acima são a <strong>política de retenção adotada</strong>. A eliminação ainda não é automatizada: não há
          rotina de descarte, e ela é feita sob solicitação ao encarregado.
        </p>
        <p>
          <strong>Não coletamos</strong> nome, CPF, endereço, CEP, telefone ou coordenadas do cliente. Do cliente, só a UF.
          O campo "código do pedido" é opcional e não deve conter dados pessoais.
        </p>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Quem acessa</h2>
        <ul>
          <li><strong>Operador</strong> (atendimento e logística): só as análises que ele mesmo registrou.</li>
          <li><strong>Gestor/auditor</strong>: o histórico geral, a auditoria, os indicadores e as revisões.</li>
          <li>Ninguém acessa o banco diretamente: só o servidor da aplicação, com credenciais protegidas.</li>
          <li>A exportação para planilha sai <strong>mascarada</strong>: região em vez de UF, mês em vez de data, faixa em vez de valor e nenhum identificador.</li>
        </ul>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Como protegemos</h2>
        <ul>
          <li>Banco PostgreSQL hospedado no Brasil (região São Paulo), com criptografia em repouso.</li>
          <li>Conexões criptografadas (TLS): navegador ↔ servidor e servidor ↔ banco.</li>
          <li>Senhas guardadas só como hash BCrypt; sessões com token de validade curta.</li>
          <li>Registro de acessos e operações, inclusive tentativas negadas.</li>
        </ul>
      </section>

      <section className="cartao">
        <h2 style={{ marginTop: 0 }}>Seus direitos</h2>
        <p>
          Acesso, correção, eliminação e informação sobre o tratamento (LGPD, art. 18), e <strong>revisão de decisão
          automatizada</strong> (art. 20): qualquer resultado pode ser revisto por um gestor em até 15 dias, e a decisão fica
          registrada.
        </p>
        <p className="campo-dica">
          Controlador: o marketplace (no projeto acadêmico, o grupo). Encarregado (DPO) indicado no projeto: Italo. Fonte dos
          dados de treino: Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0).
        </p>
      </section>
    </>
  );
}
