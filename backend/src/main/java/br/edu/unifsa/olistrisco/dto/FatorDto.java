package br.edu.unifsa.olistrisco.dto;

import io.swagger.v3.oas.annotations.media.Schema;

import java.math.BigDecimal;

/** Um dos principais fatores da predição, em linguagem simples (vem do model-service). */
@Schema(description = "Fator que mais influenciou a predição")
public record FatorDto(
        @Schema(example = "local_cliente") String fator,
        @Schema(example = "cliente em BA (Nordeste)") String descricao,
        @Schema(description = "+ aumenta o risco; - diminui", example = "+") String direcao,
        @Schema(example = "0.1093") BigDecimal contribuicao,
        @Schema(example = "cliente em BA (Nordeste) (+)") String texto) {
}
