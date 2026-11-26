package br.edu.unifsa.olistrisco.dto;

import br.edu.unifsa.olistrisco.entity.TipoPagamento;
import br.edu.unifsa.olistrisco.entity.Uf;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Set;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

/** Testes unitários das regras de qualidade no DTO (sem Spring). */
class AnaliseRequestTest {

    private final Validator validator = Validation.buildDefaultValidatorFactory().getValidator();

    private AnaliseRequest pedido(LocalDate estimada, int itens, int vendedores, TipoPagamento tipo, int parcelas) {
        return new AnaliseRequest(null, LocalDateTime.of(2018, 5, 10, 14, 30), estimada, Uf.BA, Uf.SP, "cama_mesa_banho",
                itens, vendedores, new BigDecimal("89.90"), new BigDecimal("22.50"), new BigDecimal("1200"),
                new BigDecimal("8000"), tipo, parcelas);
    }

    private Set<String> regrasVioladas(AnaliseRequest r) {
        return validator.validate(r).stream().map(ConstraintViolation::getMessage).collect(Collectors.toSet());
    }

    @Test
    void pedidoValidoNaoTemViolacoes() {
        assertThat(validator.validate(pedido(LocalDate.of(2018, 5, 30), 1, 1, TipoPagamento.CREDIT_CARD, 3))).isEmpty();
    }

    @Test
    void con01DataEstimadaAntesDaCompra() {
        assertThat(regrasVioladas(pedido(LocalDate.of(2018, 5, 1), 1, 1, TipoPagamento.CREDIT_CARD, 1)))
                .anyMatch(m -> m.contains("CON-01"));
    }

    @Test
    void con02PrazoLongoDemais() {
        assertThat(regrasVioladas(pedido(LocalDate.of(2019, 5, 1), 1, 1, TipoPagamento.CREDIT_CARD, 1)))
                .anyMatch(m -> m.contains("CON-02"));
    }

    @Test
    void con03MaisVendedoresQueItens() {
        assertThat(regrasVioladas(pedido(LocalDate.of(2018, 5, 30), 1, 2, TipoPagamento.CREDIT_CARD, 1)))
                .anyMatch(m -> m.contains("CON-03"));
    }

    @Test
    void con04ParcelamentoNoBoleto() {
        assertThat(regrasVioladas(pedido(LocalDate.of(2018, 5, 30), 1, 1, TipoPagamento.BOLETO, 3)))
                .anyMatch(m -> m.contains("CON-04"));
    }

    @Test
    void acu03ParcelasForaDaFaixa() {
        assertThat(validator.validate(pedido(LocalDate.of(2018, 5, 30), 1, 1, TipoPagamento.CREDIT_CARD, 30)))
                .anyMatch(v -> v.getPropertyPath().toString().equals("parcelas"));
    }
}
