package br.edu.unifsa.olistrisco;

import br.edu.unifsa.olistrisco.dto.FatorDto;
import br.edu.unifsa.olistrisco.entity.Papel;
import br.edu.unifsa.olistrisco.entity.Usuario;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.repository.RegistroAnaliseRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.service.ModeloClient;
import br.edu.unifsa.olistrisco.service.ModeloClient.RespostaModelo;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

/**
 * Testes de ponta a ponta da API (MockMvc + H2). O model-service é simulado com Mockito:
 * os testes não dependem de rede, de Python nem do Supabase.
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ApiIntegracaoTest {

    static final String PEDIDO = """
            {"codigoPedido":"PED-1","dataCompra":"2018-05-10T14:30:00","dataEstimadaEntrega":"2018-05-30",
             "ufCliente":"BA","ufVendedor":"SP","categoriaPrincipal":"cama_mesa_banho","qtdItens":1,"qtdVendedores":1,
             "valorProdutos":89.90,"valorFrete":22.50,"pesoTotalG":1200,"volumeTotalCm3":8000,
             "tipoPagamento":"credit_card","parcelas":3}""";

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired UsuarioRepository usuarios;
    @Autowired RegistroAnaliseRepository registros;
    @Autowired PasswordEncoder encoder;
    @MockitoBean ModeloClient modelo;

    @BeforeEach
    void preparar() {
        when(modelo.schema()).thenReturn(Map.of("campos", Map.of("categoria_principal",
                Map.of("valores", List.of("cama_mesa_banho", "moveis_decoracao", "sem_categoria")))));
        when(modelo.prever(any())).thenReturn(new RespostaModelo(new BigDecimal("0.8329"), 1, "alto",
                "Alto risco de atraso: considere priorizar o envio e avisar o cliente proativamente.",
                List.of(new FatorDto("local_cliente", "cliente em BA (Nordeste)", "+", new BigDecimal("0.11"), "cliente em BA (Nordeste) (+)")),
                "modelo-v1.0.0"));
        if (!usuarios.existsByEmailIgnoreCase("outro@teste.local")) {
            usuarios.save(new Usuario("Outro Operador", "outro@teste.local", encoder.encode("Outro@2026"), Papel.OPERADOR));
        }
        if (!usuarios.existsByEmailIgnoreCase("gestor2@teste.local")) {
            usuarios.save(new Usuario("Gestor Dois", "gestor2@teste.local", encoder.encode("Gestor2@2026"), Papel.GESTOR));
        }
    }

    // ------------------------------------------------------------------------- auxiliares
    String token(String email, String senha) throws Exception {
        String r = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"" + email + "\",\"senha\":\"" + senha + "\"}"))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return json.readTree(r).get("accessToken").asText();
    }

    String operador() throws Exception { return token("operador@teste.local", "Operador@2026"); }
    String outro() throws Exception { return token("outro@teste.local", "Outro@2026"); }
    String gestor() throws Exception { return token("gestor@teste.local", "Gestor@2026"); }

    MockHttpServletRequestBuilder com(MockHttpServletRequestBuilder b, String token) {
        return b.header("Authorization", "Bearer " + token).contentType(MediaType.APPLICATION_JSON);
    }

    JsonNode criarAnalise(String token) throws Exception {
        String r = mvc.perform(com(post("/api/analises"), token).content(PEDIDO))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return json.readTree(r);
    }

    // ------------------------------------------------------------------------- autenticação
    @Test
    @DisplayName("login correto devolve JWT e refresh token; senha errada devolve 401")
    void login() throws Exception {
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"operador@teste.local\",\"senha\":\"Operador@2026\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accessToken", not(emptyString())))
                .andExpect(jsonPath("$.refreshToken", not(emptyString())))
                .andExpect(jsonPath("$.usuario.papel").value("OPERADOR"))
                .andExpect(jsonPath("$.usuario.senhaHash").doesNotExist());
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"email\":\"operador@teste.local\",\"senha\":\"errada123\"}"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.mensagem").value("E-mail ou senha inválidos"));
    }

    @Test
    @DisplayName("sem token ou com token adulterado -> 401 no formato padrão")
    void semToken() throws Exception {
        mvc.perform(get("/api/analises")).andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.status").value(401)).andExpect(jsonPath("$.timestamp").exists());
        mvc.perform(get("/api/analises").header("Authorization", "Bearer " + operador() + "x"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    @DisplayName("refresh token é rotativo: o antigo deixa de valer depois do uso")
    void refreshRotativo() throws Exception {
        String r = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"operador@teste.local\",\"senha\":\"Operador@2026\"}")).andReturn().getResponse().getContentAsString();
        String refresh = json.readTree(r).get("refreshToken").asText();
        String corpo = "{\"refreshToken\":\"" + refresh + "\"}";
        mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON).content(corpo)).andExpect(status().isOk());
        mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON).content(corpo)).andExpect(status().isUnauthorized());
    }

    // ------------------------------------------------------------------------- análise + predição
    @Test
    @DisplayName("operador cria análise: 201, Location, predição com faixa e fatores")
    void criar() throws Exception {
        mvc.perform(com(post("/api/analises"), operador()).content(PEDIDO))
                .andExpect(status().isCreated())
                .andExpect(header().string("Location", containsString("/api/analises/")))
                .andExpect(jsonPath("$.ultimaPredicao.faixaRisco").value("ALTO"))
                .andExpect(jsonPath("$.ultimaPredicao.principaisFatores[0].texto").value("cliente em BA (Nordeste) (+)"))
                .andExpect(jsonPath("$.ultimaPredicao.versaoModelo").value("modelo-v1.0.0"))
                .andExpect(jsonPath("$.responsavel.nome").value("Operador Teste"));
    }

    @Test
    @DisplayName("entrada inválida -> 400 com a lista de campos (mesmas regras da governança)")
    void entradaInvalida() throws Exception {
        String t = operador();
        mvc.perform(com(post("/api/analises"), t).content(PEDIDO.replace("\"BA\"", "\"XX\"")))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[0].campo").value("ufCliente"));
        mvc.perform(com(post("/api/analises"), t).content(PEDIDO.replace("\"credit_card\"", "\"boleto\"")))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[*].campo", hasItem("parcelas")));
        mvc.perform(com(post("/api/analises"), t).content(PEDIDO.replace("2018-05-30", "2018-05-01")))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[*].mensagem", hasItem(containsString("CON-01"))));
        mvc.perform(com(post("/api/analises"), t).content(PEDIDO.replace("\"valorProdutos\":89.90", "\"valorProdutos\":-5")))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[*].campo", hasItem("valorProdutos")));
        mvc.perform(com(post("/api/analises"), t).content("{}"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos.length()", greaterThan(5)));
        mvc.perform(com(post("/api/analises"), t).content(PEDIDO.replace("{\"codigoPedido\"", "{\"dataEntregaReal\":\"2018-06-01\",\"codigoPedido\"")))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[0].campo").value("dataEntregaReal"));
    }

    @Test
    @DisplayName("mais de 2 casas decimais -> 400 (antes virava 0,00 no banco e dava 500)")
    void casasDecimais() throws Exception {
        String t = operador();
        for (String campo : List.of("valorProdutos", "valorFrete", "pesoTotalG", "volumeTotalCm3")) {
            mvc.perform(com(post("/api/analises"), t).content(PEDIDO.replaceAll(campo + "\":[0-9.]+", campo + "\":0.001")))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[0].campo").value(campo));
        }
    }

    @Test
    @DisplayName("erro do cliente nunca vira 500: sort inexistente 400, Content-Type errado 415, Accept errado 406")
    void errosDoCliente() throws Exception {
        String t = operador();
        mvc.perform(com(get("/api/analises").param("sort", "naoExiste"), t))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.campos[0].campo").value("sort"));
        mvc.perform(post("/api/analises").header("Authorization", "Bearer " + t).contentType(MediaType.TEXT_PLAIN).content("x"))
                .andExpect(status().isUnsupportedMediaType()).andExpect(jsonPath("$.status").value(415));
        mvc.perform(com(get("/api/analises"), t).accept(MediaType.APPLICATION_XML))
                .andExpect(status().isNotAcceptable()).andExpect(jsonPath("$.status").value(406));
    }

    @Test
    @DisplayName("categoria fora do catálogo do modelo -> 422 (ACU-09)")
    void categoriaInvalida() throws Exception {
        mvc.perform(com(post("/api/analises"), operador()).content(PEDIDO.replace("cama_mesa_banho", "nao_existe")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.campos[0].campo").value("categoriaPrincipal"));
    }

    @Test
    @DisplayName("modelo fora do ar -> 503 e nada é salvo")
    void modeloIndisponivel() throws Exception {
        when(modelo.prever(any())).thenThrow(new ApiException.ModeloIndisponivel());
        long antes = registros.count();
        mvc.perform(com(post("/api/analises"), operador()).content(PEDIDO)).andExpect(status().isServiceUnavailable());
        assertThat(registros.count()).isEqualTo(antes);
    }

    // ------------------------------------------------------------------------- autorização
    @Test
    @DisplayName("operador não vê registro de outro operador (404); gestor vê (200)")
    void isolamentoEntreOperadores() throws Exception {
        long id = criarAnalise(operador()).get("id").asLong();
        mvc.perform(com(get("/api/analises/" + id), outro())).andExpect(status().isNotFound());
        mvc.perform(com(get("/api/analises/" + id + "/predicoes"), outro())).andExpect(status().isNotFound());
        mvc.perform(com(get("/api/analises"), outro()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.conteudo[*].id", not(hasItem((int) id))));
        mvc.perform(com(get("/api/analises/" + id), gestor())).andExpect(status().isOk());
    }

    @Test
    @DisplayName("operador em rota de gestor -> 403 (e o acesso negado vai para a auditoria)")
    void operadorProibido() throws Exception {
        String t = operador();
        mvc.perform(com(get("/api/auditoria"), t)).andExpect(status().isForbidden()).andExpect(jsonPath("$.status").value(403));
        mvc.perform(com(get("/api/usuarios"), t)).andExpect(status().isForbidden());
        mvc.perform(com(get("/api/dashboard"), t)).andExpect(status().isForbidden());
        mvc.perform(com(patch("/api/revisoes/1"), t).content("{\"status\":\"EM_ANALISE\"}")).andExpect(status().isForbidden());
        mvc.perform(com(get("/api/auditoria").param("acao", "ACESSO_NEGADO"), gestor()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.totalElementos", greaterThan(0)));
    }

    @Test
    @DisplayName("GET /api/usuarios: operador recebe 403; gestor recebe 200")
    void listarUsuariosSoGestor() throws Exception {
        mvc.perform(com(get("/api/usuarios"), operador())).andExpect(status().isForbidden());
        mvc.perform(com(get("/api/usuarios"), gestor())).andExpect(status().isOk());
    }

    @Test
    @DisplayName("operador não consulta a predição criada por outro operador (404); o dono e o gestor consultam (200)")
    void predicaoDeOutroOperador() throws Exception {
        long pred = criarAnalise(operador()).get("ultimaPredicao").get("id").asLong();
        mvc.perform(com(get("/api/predicoes/" + pred), outro())).andExpect(status().isNotFound());
        mvc.perform(com(get("/api/predicoes/" + pred), operador())).andExpect(status().isOk());
        mvc.perform(com(get("/api/predicoes/" + pred), gestor())).andExpect(status().isOk());
    }

    // ------------------------------------------------------------------------- histórico e CRUD
    @Test
    @DisplayName("atualizar cria NOVA predição; a antiga continua no histórico")
    void historicoImutavel() throws Exception {
        String t = operador();
        long id = criarAnalise(t).get("id").asLong();
        mvc.perform(com(put("/api/analises/" + id), t).content(PEDIDO.replace("\"SP\"", "\"BA\"")))
                .andExpect(status().isOk()).andExpect(jsonPath("$.historico.length()").value(2));
        mvc.perform(com(post("/api/analises/" + id + "/predicoes"), t)).andExpect(status().isCreated());
        mvc.perform(com(get("/api/analises/" + id + "/predicoes"), t)).andExpect(jsonPath("$.length()").value(3));
    }

    @Test
    @DisplayName("exclusão lógica: 204, depois 404 para o operador, histórico preservado para o gestor")
    void softDelete() throws Exception {
        String t = operador();
        JsonNode a = criarAnalise(t);
        long id = a.get("id").asLong();
        long pred = a.get("ultimaPredicao").get("id").asLong();
        mvc.perform(com(delete("/api/analises/" + id), t)).andExpect(status().isNoContent());
        mvc.perform(com(get("/api/analises/" + id), t)).andExpect(status().isNotFound());
        mvc.perform(com(get("/api/predicoes/" + pred), gestor())).andExpect(status().isOk());
        assertThat(registros.findById(id)).get().matches(r -> r.getExcluidoEm() != null);
    }

    // ------------------------------------------------------------------------- revisão humana
    @Test
    @DisplayName("revisão: 201, duplicada 409, conclusão sem justificativa 400, gestor conclui 200, de novo 409")
    void revisao() throws Exception {
        String t = operador();
        long pred = criarAnalise(t).get("ultimaPredicao").get("id").asLong();
        String r = mvc.perform(com(post("/api/predicoes/" + pred + "/revisoes"), t)
                        .content("{\"motivo\":\"Cliente mora perto do centro de distribuição.\"}"))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.status").value("PENDENTE"))
                .andReturn().getResponse().getContentAsString();
        long rev = json.readTree(r).get("id").asLong();
        mvc.perform(com(post("/api/predicoes/" + pred + "/revisoes"), t).content("{\"motivo\":\"Pedindo de novo a revisão.\"}"))
                .andExpect(status().isConflict());
        String g = gestor();
        mvc.perform(com(patch("/api/revisoes/" + rev), g).content("{\"status\":\"CONCLUIDA\",\"decisao\":\"MANTIDA\"}"))
                .andExpect(status().isBadRequest());
        mvc.perform(com(patch("/api/revisoes/" + rev), g)
                        .content("{\"status\":\"CONCLUIDA\",\"decisao\":\"ALTERADA\",\"faixaRevisada\":\"MEDIO\",\"justificativa\":\"Rota local com histórico bom.\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.faixaRevisada").value("MEDIO"))
                .andExpect(jsonPath("$.revisor.nome").value("Gestor Teste"));
        mvc.perform(com(patch("/api/revisoes/" + rev), g).content("{\"status\":\"EM_ANALISE\"}")).andExpect(status().isConflict());
        mvc.perform(com(get("/api/predicoes/" + pred), t)).andExpect(jsonPath("$.faixaRisco").value("ALTO"))
                .andExpect(jsonPath("$.statusRevisao").value("CONCLUIDA"));
    }

    @Test
    @DisplayName("gestor não pode decidir a revisão que ele mesmo pediu (422)")
    void revisorDiferente() throws Exception {
        String g = gestor();
        long pred = criarAnalise(g).get("ultimaPredicao").get("id").asLong();
        String r = mvc.perform(com(post("/api/predicoes/" + pred + "/revisoes"), g).content("{\"motivo\":\"Quero revisar este caso.\"}"))
                .andReturn().getResponse().getContentAsString();
        long rev = json.readTree(r).get("id").asLong();
        mvc.perform(com(patch("/api/revisoes/" + rev), g).content("{\"status\":\"EM_ANALISE\"}")).andExpect(status().isUnprocessableEntity());
        mvc.perform(com(patch("/api/revisoes/" + rev), token("gestor2@teste.local", "Gestor2@2026")).content("{\"status\":\"EM_ANALISE\"}"))
                .andExpect(status().isOk());
    }

    @Test
    @DisplayName("Swagger/OpenAPI é público e declara o esquema bearer (cadeado)")
    void swagger() throws Exception {
        mvc.perform(get("/v3/api-docs")).andExpect(status().isOk())
                .andExpect(jsonPath("$.components.securitySchemes.bearerAuth.scheme").value("bearer"))
                .andExpect(jsonPath("$.paths['/api/analises'].post").exists())
                .andExpect(jsonPath("$.paths['/api/auditoria'].get.responses['200']").exists())
                .andExpect(jsonPath("$.paths['/api/auditoria'].get.responses['403'].content['application/json'].schema['$ref']").value("#/components/schemas/ErroResponse"))
                .andExpect(jsonPath("$.paths['/api/analises/{id}'].get.responses['404']").exists())
                .andExpect(jsonPath("$.paths['/api/auth/login'].post.responses['403']").doesNotExist());
    }

    // ------------------------------------------------------------------------- gestão
    @Test
    @DisplayName("gestor: filtros, dashboard, exportação mascarada e usuário duplicado 409")
    void gestao() throws Exception {
        criarAnalise(operador());
        String g = gestor();
        mvc.perform(com(get("/api/predicoes").param("faixa", "ALTO").param("size", "5"), g))
                .andExpect(status().isOk()).andExpect(jsonPath("$.conteudo[0].faixaRisco").value("ALTO"))
                .andExpect(jsonPath("$.tamanho").value(5));
        mvc.perform(com(get("/api/dashboard"), g)).andExpect(status().isOk())
                .andExpect(jsonPath("$.totalPredicoes", greaterThan(0))).andExpect(jsonPath("$.porFaixa.ALTO", greaterThan(0)));
        String csv = mvc.perform(com(get("/api/exportacao/predicoes.csv"), g)).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8);
        assertThat(csv).contains("regiao_cliente").contains("Nordeste").contains("op***@teste.local")
                .doesNotContain(";BA;").doesNotContain("PED-1").doesNotContain("cama_mesa_banho");
        mvc.perform(com(post("/api/usuarios"), g).content("{\"nome\":\"X\",\"email\":\"operador@teste.local\",\"senha\":\"Senha1234\",\"papel\":\"OPERADOR\"}"))
                .andExpect(status().isConflict());
    }
}
