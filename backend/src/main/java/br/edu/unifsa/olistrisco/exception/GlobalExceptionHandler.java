package br.edu.unifsa.olistrisco.exception;

import br.edu.unifsa.olistrisco.dto.ErroResponse;
import br.edu.unifsa.olistrisco.dto.ErroResponse.CampoErro;
import br.edu.unifsa.olistrisco.service.AuditoriaService;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.exc.InvalidFormatException;
import com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.ConstraintViolationException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authorization.AuthorizationDeniedException;
import org.springframework.web.HttpMediaTypeNotAcceptableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

import java.time.Instant;
import java.util.List;
import java.util.stream.Collectors;

/**
 * Tradução de TODAS as exceções para o formato padrão:
 * { timestamp, status, erro, mensagem, caminho, campos[] }.
 * Nunca devolve stack trace nem mensagem interna (DLP): o detalhe vai só para o log do servidor.
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    /** Regras @AssertTrue (CON-01..04 etc.) apontam para o campo real, para o front destacar o input certo. */
    private static final java.util.Map<String, String> CAMPO_DA_REGRA = java.util.Map.of(
            "dataEstimadaPosteriorACompra", "dataEstimadaEntrega",
            "prazoPlausivel", "dataEstimadaEntrega",
            "vendedoresAteItens", "qtdVendedores",
            "parcelamentoSoNoCredito", "parcelas",
            "conclusaoCompleta", "justificativa",
            "faixaRevisadaInformada", "faixaRevisada");
    private final AuditoriaService auditoria;

    public GlobalExceptionHandler(AuditoriaService auditoria) {
        this.auditoria = auditoria;
    }

    public static ErroResponse corpo(HttpStatus status, String mensagem, String caminho, List<CampoErro> campos) {
        return new ErroResponse(Instant.now(), status.value(), status.getReasonPhrase(), mensagem, caminho,
                campos == null ? List.of() : campos);
    }

    private ResponseEntity<ErroResponse> resposta(HttpStatus status, String mensagem, HttpServletRequest req,
                                                  List<CampoErro> campos) {
        return ResponseEntity.status(status).body(corpo(status, mensagem, req.getRequestURI(), campos));
    }

    /** 400 — Bean Validation no corpo (@Valid). Inclui as regras @AssertTrue (CON-01..04). */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ErroResponse> validacao(MethodArgumentNotValidException ex, HttpServletRequest req) {
        List<CampoErro> campos = ex.getBindingResult().getFieldErrors().stream()
                .map(f -> new CampoErro(CAMPO_DA_REGRA.getOrDefault(f.getField(), f.getField()), f.getDefaultMessage()))
                .collect(Collectors.toList());
        ex.getBindingResult().getGlobalErrors()
                .forEach(g -> campos.add(new CampoErro(g.getObjectName(), g.getDefaultMessage())));
        return resposta(HttpStatus.BAD_REQUEST, "Dados inválidos", req, campos);
    }

    /** 400 — validação em parâmetros de URL/consulta. */
    @ExceptionHandler(ConstraintViolationException.class)
    public ResponseEntity<ErroResponse> validacaoParametro(ConstraintViolationException ex, HttpServletRequest req) {
        List<CampoErro> campos = ex.getConstraintViolations().stream()
                .map(v -> new CampoErro(v.getPropertyPath().toString(), v.getMessage())).toList();
        return resposta(HttpStatus.BAD_REQUEST, "Parâmetros inválidos", req, campos);
    }

    /** 400 — JSON malformado, tipo errado, UF/pagamento fora do domínio, campo desconhecido. */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ErroResponse> jsonInvalido(HttpMessageNotReadableException ex, HttpServletRequest req) {
        Throwable causa = ex.getCause();
        if (causa instanceof UnrecognizedPropertyException u) {
            return resposta(HttpStatus.BAD_REQUEST, "Campo não permitido", req,
                    List.of(new CampoErro(u.getPropertyName(), "campo desconhecido")));
        }
        if (causa instanceof JsonMappingException m && !m.getPath().isEmpty()) {
            String campo = m.getPath().stream().map(r -> r.getFieldName() == null ? "[" + r.getIndex() + "]" : r.getFieldName())
                    .collect(Collectors.joining("."));
            String valor = causa instanceof InvalidFormatException f ? " '" + f.getValue() + "'" : "";
            return resposta(HttpStatus.BAD_REQUEST, "Dados inválidos", req,
                    List.of(new CampoErro(campo, "valor" + valor + " inválido ou em formato incorreto")));
        }
        return resposta(HttpStatus.BAD_REQUEST, "Corpo da requisição ausente ou JSON malformado", req, null);
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ErroResponse> tipoParametro(MethodArgumentTypeMismatchException ex, HttpServletRequest req) {
        return resposta(HttpStatus.BAD_REQUEST, "Parâmetro inválido", req,
                List.of(new CampoErro(ex.getName(), "valor '" + ex.getValue() + "' inválido")));
    }

    /** Exceções de negócio (404, 409, 422, 401, 503). */
    @ExceptionHandler(ApiException.class)
    public ResponseEntity<ErroResponse> negocio(ApiException ex, HttpServletRequest req) {
        return resposta(ex.getStatus(), ex.getMessage(), req, ex.getCampos());
    }

    /** 403 — @PreAuthorize negou (ex.: operador chamando endpoint de gestor). Fica no log de auditoria. */
    @ExceptionHandler({AccessDeniedException.class, AuthorizationDeniedException.class})
    public ResponseEntity<ErroResponse> acessoNegado(RuntimeException ex, HttpServletRequest req) {
        auditoria.registrarAcessoNegado(req.getMethod() + " " + req.getRequestURI());
        return resposta(HttpStatus.FORBIDDEN, "Seu perfil não tem permissão para esta operação", req, null);
    }

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<ErroResponse> metodo(HttpRequestMethodNotSupportedException ex, HttpServletRequest req) {
        return resposta(HttpStatus.METHOD_NOT_ALLOWED, "Método " + ex.getMethod() + " não suportado nesta rota", req, null);
    }

    /** 400 — ?sort= com um campo que não existe (o padrão do Spring seria 500). */
    @ExceptionHandler(PropertyReferenceException.class)
    public ResponseEntity<ErroResponse> ordenacaoInvalida(PropertyReferenceException ex, HttpServletRequest req) {
        return resposta(HttpStatus.BAD_REQUEST, "Parâmetro inválido", req,
                List.of(new CampoErro("sort", "não existe o campo '" + ex.getPropertyName() + "' para ordenar")));
    }

    /** 415 — corpo enviado em formato que a API não lê (ela só aceita JSON). */
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<ErroResponse> formatoNaoSuportado(HttpMediaTypeNotSupportedException ex, HttpServletRequest req) {
        return resposta(HttpStatus.UNSUPPORTED_MEDIA_TYPE, "Formato não suportado: envie Content-Type: application/json", req, null);
    }

    /** 406 — o cliente pediu (Accept) um formato que a API não produz. O erro sai em JSON mesmo assim. */
    @ExceptionHandler(HttpMediaTypeNotAcceptableException.class)
    public ResponseEntity<ErroResponse> formatoNaoDisponivel(HttpMediaTypeNotAcceptableException ex, HttpServletRequest req) {
        return ResponseEntity.status(HttpStatus.NOT_ACCEPTABLE).contentType(MediaType.APPLICATION_JSON)
                .body(corpo(HttpStatus.NOT_ACCEPTABLE, "Formato pedido no cabeçalho Accept não está disponível", req.getRequestURI(), null));
    }

    /** 409 — o banco recusou (ex.: dois cadastros do mesmo e-mail ao mesmo tempo). O detalhe fica só no log. */
    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<ErroResponse> integridade(DataIntegrityViolationException ex, HttpServletRequest req) {
        log.warn("Restrição do banco violada em {} {}: {}", req.getMethod(), req.getRequestURI(), ex.getMostSpecificCause().getMessage());
        return resposta(HttpStatus.CONFLICT, "Os dados conflitam com uma restrição do banco", req, null);
    }

    @ExceptionHandler(NoResourceFoundException.class)
    public ResponseEntity<ErroResponse> rotaInexistente(NoResourceFoundException ex, HttpServletRequest req) {
        return resposta(HttpStatus.NOT_FOUND, "Rota não encontrada", req, null);
    }

    /** 500 — qualquer outra coisa. A mensagem é genérica; o detalhe fica só no log. */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErroResponse> inesperado(Exception ex, HttpServletRequest req) {
        log.error("Erro inesperado em {} {}", req.getMethod(), req.getRequestURI(), ex);
        return resposta(HttpStatus.INTERNAL_SERVER_ERROR, "Erro interno. Tente novamente mais tarde.", req, null);
    }
}
