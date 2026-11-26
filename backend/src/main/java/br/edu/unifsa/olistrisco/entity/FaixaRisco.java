package br.edu.unifsa.olistrisco.entity;

/** Faixa de risco devolvida pelo modelo (cortes no metadata.json do model-service). */
public enum FaixaRisco {
    BAIXO, MEDIO, ALTO;

    public static FaixaRisco doModelo(String valor) {
        return FaixaRisco.valueOf(valor.trim().toUpperCase());
    }
}
