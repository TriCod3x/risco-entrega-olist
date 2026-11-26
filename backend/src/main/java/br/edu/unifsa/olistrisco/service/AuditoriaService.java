package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.dto.Respostas.AuditoriaResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.entity.LogAuditoria;
import br.edu.unifsa.olistrisco.mapper.Mapeador;
import br.edu.unifsa.olistrisco.repository.LogAuditoriaRepository;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import java.time.LocalDate;
import java.time.ZoneOffset;

/**
 * Log de auditoria (extra 13) e logs de acesso (controle de segurança da governança).
 * Registra QUEM fez O QUÊ, em QUAL recurso, QUANDO, de qual IP e se deu certo.
 * REQUIRES_NEW: o log é gravado numa transação própria, então fica registrado mesmo quando a
 * operação principal falha (ex.: login com senha errada, acesso negado).
 * DLP: e-mail guardado mascarado; nunca grava senha, token ou dados do pedido.
 */
@Service
public class AuditoriaService {

    private final LogAuditoriaRepository repo;

    public AuditoriaService(LogAuditoriaRepository repo) {
        this.repo = repo;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void registrar(String acao, String recurso, Long recursoId, boolean sucesso, String detalhe) {
        UsuarioAutenticado u = usuarioAtual();
        repo.save(new LogAuditoria(u == null ? null : u.id(), u == null ? null : mascararEmail(u.email()),
                acao, recurso, recursoId, ip(), sucesso, limitar(detalhe)));
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void registrarLogin(Long usuarioId, String email, boolean sucesso, String detalhe) {
        repo.save(new LogAuditoria(usuarioId, mascararEmail(email), sucesso ? "LOGIN" : "LOGIN_FALHOU",
                "auth", null, ip(), sucesso, detalhe));
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void registrarAcessoNegado(String rota) {
        registrar("ACESSO_NEGADO", "rota", null, false, rota);
    }

    @Transactional(readOnly = true)
    public Pagina<AuditoriaResponse> listar(LocalDate inicio, LocalDate fim, Long usuarioId, String acao, Pageable pageable) {
        Specification<LogAuditoria> spec = (root, q, cb) -> cb.conjunction();
        if (inicio != null) {
            spec = spec.and((r, q, cb) -> cb.greaterThanOrEqualTo(r.get("criadoEm"), inicio.atStartOfDay().toInstant(ZoneOffset.UTC)));
        }
        if (fim != null) {
            spec = spec.and((r, q, cb) -> cb.lessThan(r.get("criadoEm"), fim.plusDays(1).atStartOfDay().toInstant(ZoneOffset.UTC)));
        }
        if (usuarioId != null) {
            spec = spec.and((r, q, cb) -> cb.equal(r.get("usuarioId"), usuarioId));
        }
        if (acao != null && !acao.isBlank()) {
            spec = spec.and((r, q, cb) -> cb.equal(r.get("acao"), acao.trim().toUpperCase()));
        }
        return Pagina.de(repo.findAll(spec, pageable).map(Mapeador::auditoria));
    }

    /** "operador@olist.local" -> "op***@olist.local" */
    public static String mascararEmail(String email) {
        if (email == null || !email.contains("@")) return null;
        String[] p = email.split("@", 2);
        String nome = p[0].length() <= 2 ? p[0].charAt(0) + "*" : p[0].substring(0, 2) + "***";
        return nome + "@" + p[1];
    }

    private static UsuarioAutenticado usuarioAtual() {
        var auth = SecurityContextHolder.getContext().getAuthentication();
        return auth != null && auth.getPrincipal() instanceof UsuarioAutenticado u ? u : null;
    }

    private static String ip() {
        if (RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes a) {
            HttpServletRequest req = a.getRequest();
            return req.getRemoteAddr();
        }
        return null;
    }

    private static String limitar(String s) {
        return s == null || s.length() <= 300 ? s : s.substring(0, 300);
    }
}
