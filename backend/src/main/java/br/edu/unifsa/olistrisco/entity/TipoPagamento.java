package br.edu.unifsa.olistrisco.entity;

import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

import java.util.Arrays;

/**
 * Meio de pagamento (regra ACU-08). O código (credit_card, boleto...) é o mesmo da base Olist e
 * do model-service; por isso o JSON e o banco usam o código, não o nome da constante Java.
 */
public enum TipoPagamento {
    CREDIT_CARD("credit_card"), BOLETO("boleto"), VOUCHER("voucher"), DEBIT_CARD("debit_card");

    private final String codigo;

    TipoPagamento(String codigo) {
        this.codigo = codigo;
    }

    @JsonValue
    public String getCodigo() {
        return codigo;
    }

    @JsonCreator
    public static TipoPagamento deCodigo(String codigo) {
        return Arrays.stream(values()).filter(t -> t.codigo.equalsIgnoreCase(codigo)).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("tipo de pagamento inválido: " + codigo));
    }

    /** Grava o código no banco (o CHECK da tabela usa os códigos). */
    @Converter(autoApply = true)
    public static class ConversorJpa implements AttributeConverter<TipoPagamento, String> {
        @Override
        public String convertToDatabaseColumn(TipoPagamento t) {
            return t == null ? null : t.codigo;
        }

        @Override
        public TipoPagamento convertToEntityAttribute(String c) {
            return c == null ? null : deCodigo(c);
        }
    }
}
