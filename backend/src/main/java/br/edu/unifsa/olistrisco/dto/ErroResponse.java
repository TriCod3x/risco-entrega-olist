package br.edu.unifsa.olistrisco.dto;

import io.swagger.v3.oas.annotations.media.Schema;

import java.time.Instant;
import java.util.List;

/** Formato PADRÃO de erro de toda a API (o model-service usa o mesmo). */
@Schema(description = "Erro padronizado")
public record ErroResponse(
        @Schema(example = "2026-11-26T12:00:00Z") Instant timestamp,
        @Schema(example = "400") int status,
        @Schema(example = "Bad Request") String erro,
        @Schema(example = "Dados inválidos") String mensagem,
        @Schema(example = "/api/analises") String caminho,
        List<CampoErro> campos) {

    public record CampoErro(@Schema(example = "ufCliente") String campo,
                            @Schema(example = "valor inválido") String mensagem) {
    }
}
