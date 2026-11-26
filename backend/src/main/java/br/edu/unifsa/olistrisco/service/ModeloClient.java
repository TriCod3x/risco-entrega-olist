package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.config.AppProperties;
import br.edu.unifsa.olistrisco.dto.ErroResponse.CampoErro;
import br.edu.unifsa.olistrisco.dto.FatorDto;
import br.edu.unifsa.olistrisco.entity.RegistroAnalise;
import br.edu.unifsa.olistrisco.exception.ApiException;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Cliente HTTP do model-service (FastAPI). O Java não lê o .joblib do scikit-learn, então o modelo
 * fica atrás desse serviço interno. Envia o pedido em snake_case (formato do input_schema.json).
 *
 * CACHE (extra 19): só /model-info e /input-schema, por 10 min (application.yml). Eles mudam apenas
 * quando um novo modelo é implantado, e são consultados a cada análise (validação de categoria) e
 * a cada tela. As PREDIÇÕES nunca vão para cache: cada execução precisa gerar uma linha nova no
 * histórico imutável, e a resposta é ligada a um pedido específico.
 */
@Component
public class ModeloClient {

    private static final Logger log = LoggerFactory.getLogger(ModeloClient.class);
    private final RestClient http;
    private final ObjectMapper mapper;

    /** Resposta do POST /predict do model-service. */
    public record RespostaModelo(
            BigDecimal probabilidade,
            Integer classe,
            @JsonProperty("faixa_risco") String faixaRisco,
            String mensagem,
            @JsonProperty("principais_fatores") List<FatorDto> principaisFatores,
            @JsonProperty("versao_modelo") String versaoModelo) {
    }

    public ModeloClient(AppProperties props, ObjectMapper mapper) {
        this.mapper = mapper;
        var fabrica = new SimpleClientHttpRequestFactory();
        fabrica.setConnectTimeout(props.modelService().timeoutMs());
        fabrica.setReadTimeout(props.modelService().timeoutMs());
        var builder = RestClient.builder().baseUrl(props.modelService().url()).requestFactory(fabrica);
        String token = props.modelService().token();
        if (token != null && !token.isBlank()) {
            builder.defaultHeader("X-Service-Token", token);
        }
        this.http = builder.build();
    }

    /** Monta a entrada no formato original esperado pelo modelo (também é gravada na predição). */
    public static Map<String, Object> entradaDoModelo(RegistroAnalise r) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("data_compra", r.getDataCompra().toString());
        m.put("data_estimada_entrega", r.getDataEstimadaEntrega().toString());
        m.put("uf_cliente", r.getUfCliente().name());
        m.put("uf_vendedor", r.getUfVendedor().name());
        m.put("categoria_principal", r.getCategoriaPrincipal());
        m.put("qtd_itens", r.getQtdItens());
        m.put("qtd_vendedores", r.getQtdVendedores());
        m.put("valor_produtos", r.getValorProdutos());
        m.put("valor_frete", r.getValorFrete());
        m.put("peso_total_g", r.getPesoTotalG());
        m.put("volume_total_cm3", r.getVolumeTotalCm3());
        m.put("tipo_pagamento", r.getTipoPagamento().getCodigo());
        m.put("parcelas", r.getParcelas());
        return m;
    }

    public RespostaModelo prever(Map<String, Object> entrada) {
        try {
            return http.post().uri("/predict").body(entrada).retrieve().body(RespostaModelo.class);
        } catch (RestClientResponseException e) {
            if (e.getStatusCode().value() == HttpStatus.UNPROCESSABLE_ENTITY.value()) {
                // o model-service recusou por regra de qualidade: repassa como 422 com os campos
                throw new ApiException.RegraNegocio("O pedido viola regras de qualidade do modelo", camposDoErro(e));
            }
            log.error("model-service respondeu {} em /predict", e.getStatusCode());
            throw new ApiException.ModeloIndisponivel();
        } catch (RestClientException e) {
            log.error("model-service inacessível: {}", e.getMessage());
            throw new ApiException.ModeloIndisponivel();
        }
    }

    @Cacheable("modelo-info")
    public Map<String, Object> info() {
        return get("/model-info");
    }

    @Cacheable("modelo-schema")
    public Map<String, Object> schema() {
        return get("/input-schema");
    }

    private Map<String, Object> get(String rota) {
        try {
            return http.get().uri(rota).retrieve().body(new ParameterizedTypeReference<Map<String, Object>>() {
            });
        } catch (RestClientException e) {
            log.error("model-service inacessível em {}: {}", rota, e.getMessage());
            throw new ApiException.ModeloIndisponivel();
        }
    }

    private List<CampoErro> camposDoErro(RestClientResponseException e) {
        List<CampoErro> campos = new ArrayList<>();
        try {
            JsonNode corpo = mapper.readTree(e.getResponseBodyAsString());
            for (JsonNode c : corpo.path("campos")) {
                campos.add(new CampoErro(c.path("campo").asText(), c.path("mensagem").asText()
                        + (c.hasNonNull("regra") ? " (" + c.get("regra").asText() + ")" : "")));
            }
        } catch (Exception ignorado) {
            // corpo inesperado: devolve sem detalhes
        }
        return campos;
    }
}
