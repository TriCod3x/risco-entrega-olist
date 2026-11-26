package br.edu.unifsa.olistrisco.exception;

import br.edu.unifsa.olistrisco.dto.ErroResponse.CampoErro;
import org.springframework.http.HttpStatus;

import java.util.List;

/**
 * Exceções de negócio. Cada subclasse define o status HTTP; o GlobalExceptionHandler transforma
 * qualquer uma delas no ErroResponse padronizado.
 */
public abstract class ApiException extends RuntimeException {

    private final HttpStatus status;
    private final List<CampoErro> campos;

    protected ApiException(HttpStatus status, String mensagem, List<CampoErro> campos) {
        super(mensagem);
        this.status = status;
        this.campos = campos == null ? List.of() : List.copyOf(campos);
    }

    public HttpStatus getStatus() {
        return status;
    }

    public List<CampoErro> getCampos() {
        return campos;
    }

    /** 404 — não existe OU o usuário não pode vê-lo (não revelamos qual dos dois). */
    public static class RecursoNaoEncontrado extends ApiException {
        public RecursoNaoEncontrado(String recurso, Long id) {
            super(HttpStatus.NOT_FOUND, recurso + " " + id + " não encontrado", null);
        }
    }

    /** 409 — conflito com o estado atual (e-mail já cadastrado, revisão já pendente...). */
    public static class Conflito extends ApiException {
        public Conflito(String mensagem) {
            super(HttpStatus.CONFLICT, mensagem, null);
        }
    }

    /** 422 — dados bem formados, mas que violam uma regra de negócio/qualidade. */
    public static class RegraNegocio extends ApiException {
        public RegraNegocio(String mensagem) {
            super(HttpStatus.UNPROCESSABLE_ENTITY, mensagem, null);
        }

        public RegraNegocio(String mensagem, List<CampoErro> campos) {
            super(HttpStatus.UNPROCESSABLE_ENTITY, mensagem, campos);
        }
    }

    /** 401 — credenciais ou token inválidos. */
    public static class NaoAutenticado extends ApiException {
        public NaoAutenticado(String mensagem) {
            super(HttpStatus.UNAUTHORIZED, mensagem, null);
        }
    }

    /** 503 — o serviço do modelo não respondeu. */
    public static class ModeloIndisponivel extends ApiException {
        public ModeloIndisponivel() {
            super(HttpStatus.SERVICE_UNAVAILABLE, "O serviço do modelo está indisponível. Tente novamente em instantes.", null);
        }
    }
}
