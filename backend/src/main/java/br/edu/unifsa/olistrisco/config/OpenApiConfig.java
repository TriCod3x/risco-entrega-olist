package br.edu.unifsa.olistrisco.config;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.info.License;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Swagger em /swagger-ui.html. O esquema "bearerAuth" faz aparecer o CADEADO: clique em
 * "Authorize", cole o accessToken do /api/auth/login e as chamadas passam a levar o token.
 */
@Configuration
public class OpenApiConfig {

    public static final String BEARER = "bearerAuth";

    @Bean
    public OpenAPI openApi() {
        return new OpenAPI()
                .info(new Info()
                        .title("API — Risco de atraso na entrega (Olist)")
                        .version("1.0.0")
                        .description("""
                                Back-end do Trabalho Final Integrado (UNIFSA). Recebe os dados de um pedido no momento da \
                                compra, chama o serviço do modelo e guarda o histórico IMUTÁVEL de predições.

                                **Como autenticar:** POST /api/auth/login com um usuário de teste (ver .env.example), \
                                copie o `accessToken`, clique em **Authorize** e cole o token.

                                **Perfis:** OPERADOR (faz análises e vê só as próprias) e GESTOR (vê tudo, auditoria, \
                                dashboard, exportação, usuários e decide revisões).

                                **Erros:** sempre no formato `{timestamp, status, erro, mensagem, caminho, campos[]}`.""")
                        .license(new License().name("Dados: Olist CC BY-NC-SA 4.0")))
                .components(new Components().addSecuritySchemes(BEARER, new SecurityScheme()
                        .type(SecurityScheme.Type.HTTP).scheme("bearer").bearerFormat("JWT")
                        .description("accessToken obtido em POST /api/auth/login")))
                .addSecurityItem(new SecurityRequirement().addList(BEARER));
    }
}
