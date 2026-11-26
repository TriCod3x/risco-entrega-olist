package br.edu.unifsa.olistrisco.controller;

import br.edu.unifsa.olistrisco.service.ModeloClient;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.security.SecurityRequirements;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * O front-end nunca fala com o model-service: estes endpoints repassam (com cache) as informações
 * do modelo de que as telas precisam.
 */
@RestController
@Tag(name = "6. Modelo", description = "Informações do modelo para as telas (selects, transparência)")
public class ModeloController {

    private final ModeloClient modelo;

    public ModeloController(ModeloClient modelo) {
        this.modelo = modelo;
    }

    @GetMapping("/api/modelo/schema")
    @Operation(summary = "Campos e valores válidos (para montar o formulário)")
    public Map<String, Object> schema() {
        return modelo.schema();
    }

    @GetMapping("/api/modelo/info")
    @Operation(summary = "Metadata completo do modelo (versão, métricas, limiar, faixas)")
    public Map<String, Object> info() {
        return modelo.info();
    }

    @GetMapping("/api/publico/modelo")
    @SecurityRequirements
    @Operation(summary = "Resumo público do modelo (página de transparência)",
            description = "Sem login: versão, data, métricas no teste, faixas e limites de uso.")
    public Map<String, Object> publico() {
        Map<String, Object> i = modelo.info();
        Map<String, Object> r = new LinkedHashMap<>();
        for (String k : List.of("versao_modelo", "data_treino", "algoritmo", "variante", "periodo_treino", "periodo_teste",
                "n_treino", "n_teste", "metrica_principal", "metricas_teste", "metricas_teste_dummy", "faixas",
                "faixas_teste", "features_entrada", "features_fora_do_modelo")) {
            if (i.containsKey(k)) r.put(k, i.get(k));
        }
        return r;
    }
}
