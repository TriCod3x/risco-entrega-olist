package br.edu.unifsa.olistrisco.dto;

import br.edu.unifsa.olistrisco.entity.DecisaoRevisao;
import br.edu.unifsa.olistrisco.entity.FaixaRisco;
import br.edu.unifsa.olistrisco.entity.Papel;
import br.edu.unifsa.olistrisco.entity.StatusRevisao;
import com.fasterxml.jackson.annotation.JsonIgnore;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.*;

/** DTOs de ENTRADA (exceto AnaliseRequest, que tem arquivo próprio pelo tamanho). */
public final class Requisicoes {

    private Requisicoes() {
    }

    /** Senha: 8+ caracteres com letra e número. BCrypt só usa os primeiros 72 bytes. */
    static final String REGEX_SENHA = "^(?=.*[A-Za-z])(?=.*\\d).{8,72}$";

    @Schema(description = "Credenciais")
    public record LoginRequest(
            @Schema(example = "operador@olist.local") @NotBlank @Email String email,
            @Schema(example = "Operador@2026") @NotBlank String senha) {
    }

    @Schema(description = "Renovação do token de acesso")
    public record RefreshRequest(@NotBlank String refreshToken) {
    }

    @Schema(description = "Novo usuário (só GESTOR)")
    public record UsuarioCriarRequest(
            @NotBlank @Size(max = 120) String nome,
            @NotBlank @Email @Size(max = 160) String email,
            @NotBlank @Pattern(regexp = REGEX_SENHA, message = "a senha precisa de 8 a 72 caracteres, com letras e números") String senha,
            @NotNull Papel papel) {
    }

    @Schema(description = "Alteração de usuário (só GESTOR). Senha é opcional: se vier, é trocada.")
    public record UsuarioAtualizarRequest(
            @NotBlank @Size(max = 120) String nome,
            @NotNull Papel papel,
            @NotNull Boolean ativo,
            @Pattern(regexp = REGEX_SENHA, message = "a senha precisa de 8 a 72 caracteres, com letras e números") String senha) {
    }

    @Schema(description = "Pedido de revisão humana de uma predição")
    public record RevisaoRequest(
            @Schema(example = "Cliente informou que mora perto do centro de distribuição; o risco alto parece indevido.")
            @NotBlank @Size(min = 10, max = 1000) String motivo) {
    }

    @Schema(description = "Andamento/decisão de uma revisão (só GESTOR)")
    public record RevisaoDecisaoRequest(
            @NotNull StatusRevisao status,
            @Schema(description = "Obrigatória ao concluir") DecisaoRevisao decisao,
            @Schema(description = "Obrigatória quando a decisão é ALTERADA") FaixaRisco faixaRevisada,
            @Size(max = 1000) String justificativa) {

        @JsonIgnore
        @AssertTrue(message = "ao concluir, informe a decisão e a justificativa (mínimo 10 caracteres)")
        public boolean isConclusaoCompleta() {
            if (status != StatusRevisao.CONCLUIDA) return true;
            return decisao != null && justificativa != null && justificativa.trim().length() >= 10;
        }

        @JsonIgnore
        @AssertTrue(message = "quando a decisão é ALTERADA, informe a faixa revisada")
        public boolean isFaixaRevisadaInformada() {
            return decisao != DecisaoRevisao.ALTERADA || faixaRevisada != null;
        }
    }
}
