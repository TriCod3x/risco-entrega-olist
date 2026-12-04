package br.edu.unifsa.olistrisco.dto;

import br.edu.unifsa.olistrisco.entity.TipoPagamento;
import br.edu.unifsa.olistrisco.entity.Uf;
import com.fasterxml.jackson.annotation.JsonIgnore;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;

/**
 * Dados do pedido no momento da compra. As anotações são as MESMAS regras de qualidade de
 * ml/quality_rules.py (reports/relatorio_qualidade.md) — o ID da regra está em cada comentário.
 * @Digits: o banco guarda 2 casas decimais; sem ele, 0.001 passaria aqui e viraria 0.00 no banco.
 * A regra ACU-09 (categoria no catálogo) depende da lista do modelo e é checada no serviço (422).
 */
@Schema(description = "Pedido a ser analisado (formato original do modelo)")
public record AnaliseRequest(

        @Schema(description = "Código interno do pedido (opcional; sem dado pessoal)", example = "PED-2018-000123")
        @Size(max = 40) @Pattern(regexp = "^[A-Za-z0-9-]*$", message = "use apenas letras, números e hífen")
        String codigoPedido,

        @Schema(description = "Data e hora da compra", example = "2018-05-10T14:30:00")
        @NotNull @PastOrPresent                                             // COM-01, TEM-02
        LocalDateTime dataCompra,

        @Schema(description = "Data de entrega prometida ao cliente", example = "2018-05-30")
        @NotNull                                                            // COM-01 (CON-01/02 abaixo)
        LocalDate dataEstimadaEntrega,

        @Schema(description = "UF do cliente", example = "BA")
        @NotNull Uf ufCliente,                                              // ACU-04

        @Schema(description = "UF do vendedor do item principal", example = "SP")
        @NotNull Uf ufVendedor,                                             // ACU-05

        @Schema(description = "Categoria do item mais caro (lista em GET /api/modelo/schema)", example = "cama_mesa_banho")
        @NotBlank @Size(max = 80) String categoriaPrincipal,               // COM-01 (+ ACU-09 no serviço)

        @Schema(example = "1") @NotNull @Min(1) @Max(50) Integer qtdItens,             // ACU-10
        @Schema(example = "1") @NotNull @Min(1) @Max(50) Integer qtdVendedores,        // ACU-10

        @Schema(description = "Soma dos preços (R$)", example = "89.90")
        @Digits(integer = 10, fraction = 2, message = "use no máximo 2 casas decimais")
        @NotNull @Positive @DecimalMax("50000") BigDecimal valorProdutos,  // ACU-01, ACU-11

        @Schema(description = "Soma dos fretes (R$)", example = "22.50")
        @Digits(integer = 10, fraction = 2, message = "use no máximo 2 casas decimais")
        @NotNull @PositiveOrZero @DecimalMax("5000") BigDecimal valorFrete, // ACU-02, ACU-11

        @Schema(description = "Peso total (g)", example = "1200")
        @Digits(integer = 10, fraction = 2, message = "use no máximo 2 casas decimais")
        @NotNull @Positive @DecimalMax("500000") BigDecimal pesoTotalG,    // ACU-06, ACU-11

        @Schema(description = "Volume total (cm³)", example = "8000")
        @Digits(integer = 12, fraction = 2, message = "use no máximo 2 casas decimais")
        @NotNull @Positive @DecimalMax("10000000") BigDecimal volumeTotalCm3, // ACU-07, ACU-11

        @Schema(description = "Meio de pagamento principal", example = "credit_card")
        @NotNull TipoPagamento tipoPagamento,                               // ACU-08

        @Schema(example = "3") @NotNull @Min(1) @Max(24) Integer parcelas    // ACU-03
) {

    /** CON-01: a data prometida tem de ser posterior à compra. */
    @JsonIgnore
    @AssertTrue(message = "a data estimada de entrega deve ser posterior à data da compra (CON-01)")
    public boolean isDataEstimadaPosteriorACompra() {
        if (dataCompra == null || dataEstimadaEntrega == null) return true;
        return dataEstimadaEntrega.atStartOfDay().isAfter(dataCompra);
    }

    /** CON-02: prazo prometido entre 1 e 180 dias. */
    @JsonIgnore
    @AssertTrue(message = "o prazo prometido deve ficar entre 1 e 180 dias (CON-02)")
    public boolean isPrazoPlausivel() {
        if (dataCompra == null || dataEstimadaEntrega == null || !isDataEstimadaPosteriorACompra()) return true;
        double dias = Duration.between(dataCompra, dataEstimadaEntrega.atStartOfDay()).toMinutes() / 1440.0;
        return dias >= 1 && dias <= 180;
    }

    /** CON-03: não pode haver mais vendedores do que itens. */
    @JsonIgnore
    @AssertTrue(message = "a quantidade de vendedores não pode ser maior que a de itens (CON-03)")
    public boolean isVendedoresAteItens() {
        if (qtdItens == null || qtdVendedores == null) return true;
        return qtdVendedores <= qtdItens;
    }

    /** CON-04: parcelamento (> 1) só no cartão de crédito. */
    @JsonIgnore
    @AssertTrue(message = "parcelamento (mais de 1 parcela) só é permitido no cartão de crédito (CON-04)")
    public boolean isParcelamentoSoNoCredito() {
        if (parcelas == null || tipoPagamento == null) return true;
        return parcelas <= 1 || tipoPagamento == TipoPagamento.CREDIT_CARD;
    }
}
