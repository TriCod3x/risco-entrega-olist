package br.edu.unifsa.olistrisco.dto;

import br.edu.unifsa.olistrisco.entity.*;
import io.swagger.v3.oas.annotations.media.Schema;
import org.springframework.data.domain.Page;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

/**
 * DTOs de SAÍDA da API, agrupados num só arquivo para facilitar a leitura. Nenhum deles expõe
 * entidade JPA nem campo sensível (hash de senha, token, ID pseudonimizado).
 */
public final class Respostas {

    private Respostas() {
    }

    @Schema(description = "Resumo de usuário (id e nome)")
    public record UsuarioResumo(Long id, String nome) {
    }

    @Schema(description = "Usuário")
    public record UsuarioResponse(Long id, String nome, String email, Papel papel, boolean ativo, Instant criadoEm) {
    }

    @Schema(description = "Resultado de uma execução do modelo (linha do histórico imutável)")
    public record PredicaoResponse(
            Long id,
            Long registroId,
            UsuarioResumo usuario,
            @Schema(description = "Escore de risco (0 a 1). Não é a chance exata de atraso — ver model card.", example = "0.8329")
            BigDecimal probabilidade,
            @Schema(description = "1 = acima do limiar (sinalizado)", example = "1") Integer classe,
            FaixaRisco faixaRisco,
            @Schema(example = "Alto risco de atraso: considere priorizar o envio e avisar o cliente proativamente.") String mensagem,
            List<FatorDto> principaisFatores,
            @Schema(example = "modelo-v1.0.0") String versaoModelo,
            Instant criadoEm,
            @Schema(description = "Status da revisão humana mais recente (nulo se nunca pedida)") StatusRevisao statusRevisao,
            Long revisaoId) {
    }

    @Schema(description = "Registro de análise (dados do pedido) com a última predição e, no detalhe, o histórico")
    public record AnaliseResponse(
            Long id, String codigoPedido, LocalDateTime dataCompra, LocalDate dataEstimadaEntrega,
            Uf ufCliente, Uf ufVendedor, String categoriaPrincipal, Integer qtdItens, Integer qtdVendedores,
            BigDecimal valorProdutos, BigDecimal valorFrete, BigDecimal pesoTotalG, BigDecimal volumeTotalCm3,
            TipoPagamento tipoPagamento, Integer parcelas,
            UsuarioResumo responsavel, Instant criadoEm, Instant atualizadoEm,
            PredicaoResponse ultimaPredicao,
            @Schema(description = "Histórico completo (só no GET por id)") List<PredicaoResponse> historico) {
    }

    @Schema(description = "Solicitação de revisão humana (LGPD art. 20)")
    public record RevisaoResponse(
            Long id, Long predicaoId, Long registroId, FaixaRisco faixaOriginal, BigDecimal probabilidade,
            UsuarioResumo solicitante, String motivo, StatusRevisao status, UsuarioResumo revisor,
            DecisaoRevisao decisao, FaixaRisco faixaRevisada, String justificativa,
            Instant criadoEm, Instant prazoLimite, Instant decididoEm,
            @Schema(description = "true se passou do prazo de 15 dias sem conclusão") boolean atrasada) {
    }

    @Schema(description = "Entrada do log de auditoria")
    public record AuditoriaResponse(Long id, Long usuarioId, String email, String acao, String recurso, Long recursoId,
                                    String ip, boolean sucesso, String detalhe, Instant criadoEm) {
    }

    @Schema(description = "Tokens de acesso")
    public record TokenResponse(
            @Schema(description = "JWT de acesso — enviar em Authorization: Bearer <token>") String accessToken,
            @Schema(description = "Token para renovar o acesso (POST /api/auth/refresh)") String refreshToken,
            @Schema(example = "Bearer") String tipo,
            @Schema(description = "Validade do accessToken em segundos", example = "1800") long expiraEmSegundos,
            UsuarioResponse usuario) {
    }

    @Schema(description = "Indicadores para o gestor")
    public record DashboardResponse(LocalDate inicio, LocalDate fim, long totalPredicoes,
                                    Map<FaixaRisco, Long> porFaixa, Map<FaixaRisco, Double> percentualPorFaixa,
                                    List<PorUsuario> porUsuario, List<PontoEvolucao> evolucao,
                                    long revisoesEmAberto, long revisoesAtrasadas) {
        public record PorUsuario(Long usuarioId, String nome, long total, long alto) {
        }

        public record PontoEvolucao(LocalDate dia, long total, long baixo, long medio, long alto) {
        }
    }

    @Schema(description = "Página de resultados")
    public record Pagina<T>(List<T> conteudo, int pagina, int tamanho, long totalElementos, int totalPaginas) {
        public static <T> Pagina<T> de(Page<T> p) {
            return new Pagina<>(p.getContent(), p.getNumber(), p.getSize(), p.getTotalElements(), p.getTotalPages());
        }
    }
}
