package br.edu.unifsa.olistrisco.config;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.Operation;
import io.swagger.v3.oas.models.PathItem;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.info.License;
import io.swagger.v3.oas.models.media.Content;
import io.swagger.v3.oas.models.media.MediaType;
import io.swagger.v3.oas.models.media.Schema;
import io.swagger.v3.oas.models.responses.ApiResponse;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import org.springdoc.core.customizers.OpenApiCustomizer;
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
                                Back-end do sistema de risco de atraso na entrega. Recebe os dados de um pedido no momento da \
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

    /**
     * Documenta em um lugar só os erros que valem para toda rota protegida (401, 403, 404, 429), para
     * não repetir as mesmas anotações em cada método. Todo erro usa o corpo padrão ErroResponse.
     */
    @Bean
    public OpenApiCustomizer errosPadrao() {
        return api -> api.getPaths().forEach((rota, item) -> item.readOperationsMap().forEach((metodo, op) -> {
            boolean publica = op.getSecurity() != null && op.getSecurity().isEmpty();
            if (!publica) {
                incluir(op, "401", "Sem token válido");
                if (soGestor(rota, metodo)) incluir(op, "403", "Perfil sem permissão (só GESTOR)");
                if (rota.contains("{id}")) incluir(op, "404", "Não existe ou não é visível para este usuário");
                if (metodo != PathItem.HttpMethod.GET) incluir(op, "429", "Muitas requisições (rate limit)");
            }
            op.getResponses().forEach((codigo, r) -> {
                if (codigo.startsWith("4") || codigo.startsWith("5")) r.setContent(corpoDeErro());
            });
        }));
    }

    private static boolean soGestor(String rota, PathItem.HttpMethod metodo) {
        return rota.startsWith("/api/auditoria") || rota.startsWith("/api/dashboard") || rota.startsWith("/api/exportacao")
                || rota.startsWith("/api/usuarios") || (rota.startsWith("/api/revisoes") && metodo == PathItem.HttpMethod.PATCH);
    }

    private static void incluir(Operation op, String codigo, String descricao) {
        op.getResponses().computeIfAbsent(codigo, c -> new ApiResponse().description(descricao));
    }

    private static Content corpoDeErro() {
        return new Content().addMediaType("application/json",
                new MediaType().schema(new Schema<>().$ref("#/components/schemas/ErroResponse")));
    }
}
