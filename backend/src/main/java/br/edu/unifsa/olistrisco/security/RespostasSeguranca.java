package br.edu.unifsa.olistrisco.security;

import br.edu.unifsa.olistrisco.exception.GlobalExceptionHandler;
import br.edu.unifsa.olistrisco.service.AuditoriaService;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.stereotype.Component;

import java.io.IOException;

/**
 * Respostas 401/403/429 geradas ANTES de chegar ao controller (nos filtros), no mesmo
 * formato de erro padrão da API.
 */
@Component
public class RespostasSeguranca implements AuthenticationEntryPoint, AccessDeniedHandler {

    private final ObjectMapper mapper;
    private final AuditoriaService auditoria;

    public RespostasSeguranca(ObjectMapper mapper, AuditoriaService auditoria) {
        this.mapper = mapper;
        this.auditoria = auditoria;
    }

    /** 401: rota protegida sem token válido. */
    @Override
    public void commence(HttpServletRequest req, HttpServletResponse res,
                         org.springframework.security.core.AuthenticationException ex) throws IOException {
        escrever(res, HttpStatus.UNAUTHORIZED, "Autenticação necessária: envie um token válido em Authorization: Bearer", req);
    }

    /** 403: autenticado, mas sem o papel exigido pela rota. */
    @Override
    public void handle(HttpServletRequest req, HttpServletResponse res,
                       org.springframework.security.access.AccessDeniedException ex) throws IOException {
        auditoria.registrarAcessoNegado(req.getMethod() + " " + req.getRequestURI());
        escrever(res, HttpStatus.FORBIDDEN, "Seu perfil não tem permissão para esta operação", req);
    }

    public void escrever(HttpServletResponse res, HttpStatus status, String mensagem, HttpServletRequest req)
            throws IOException {
        res.setStatus(status.value());
        res.setContentType(MediaType.APPLICATION_JSON_VALUE);
        res.setCharacterEncoding("UTF-8");
        mapper.writeValue(res.getOutputStream(), GlobalExceptionHandler.corpo(status, mensagem, req.getRequestURI(), null));
    }
}
