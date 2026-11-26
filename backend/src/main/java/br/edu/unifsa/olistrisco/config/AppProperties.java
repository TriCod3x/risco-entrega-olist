package br.edu.unifsa.olistrisco.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/** Propriedades "app.*" do application.yml, tipadas. Valores sensíveis vêm do .env. */
@ConfigurationProperties(prefix = "app")
public record AppProperties(Jwt jwt, Cors cors, ModelService modelService, Revisao revisao,
                            RateLimit rateLimit, Seed seed) {

    public record Jwt(String secret, long expiracaoMinutos, long refreshExpiracaoDias) {
    }

    public record Cors(String origens) {
    }

    public record ModelService(String url, String token, int timeoutMs) {
    }

    public record Revisao(int prazoDias) {
    }

    public record RateLimit(int loginPorMinuto, int escritaPorMinuto) {
    }

    public record Seed(Conta operador, Conta gestor) {
        public record Conta(String nome, String email, String senha) {
        }
    }
}
