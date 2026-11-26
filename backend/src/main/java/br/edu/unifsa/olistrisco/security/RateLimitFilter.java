package br.edu.unifsa.olistrisco.security;

import br.edu.unifsa.olistrisco.config.AppProperties;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Rate limiting (extra 18) — janela fixa de 1 minuto, em memória:
 *  - login: N tentativas por IP (dificulta força bruta de senha);
 *  - escritas autenticadas (POST/PUT/PATCH/DELETE): N por usuário (evita abuso do modelo).
 * Estourou -> 429 Too Many Requests. Em memória basta para uma instância; com várias
 * instâncias seria preciso um contador compartilhado (ex.: Redis).
 */
@Component
public class RateLimitFilter extends OncePerRequestFilter {

    private record Janela(long inicioMinuto, int contagem) {
    }

    private final Map<String, Janela> contadores = new ConcurrentHashMap<>();
    private final AppProperties props;
    private final RespostasSeguranca respostas;

    public RateLimitFilter(AppProperties props, RespostasSeguranca respostas) {
        this.props = props;
        this.respostas = respostas;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        String chave = null;
        int limite = 0;
        if (req.getRequestURI().startsWith("/api/auth/login") && "POST".equals(req.getMethod())) {
            chave = "login:" + req.getRemoteAddr();
            limite = props.rateLimit().loginPorMinuto();
        } else if (!"GET".equals(req.getMethod()) && req.getRequestURI().startsWith("/api/")
                && SecurityContextHolder.getContext().getAuthentication() != null
                && SecurityContextHolder.getContext().getAuthentication().getPrincipal() instanceof UsuarioAutenticado u) {
            chave = "escrita:" + u.id();
            limite = props.rateLimit().escritaPorMinuto();
        }
        if (chave != null && limite > 0 && !permitir(chave, limite)) {
            res.setHeader("Retry-After", "60");
            respostas.escrever(res, HttpStatus.TOO_MANY_REQUESTS, "Muitas requisições. Aguarde um minuto e tente de novo.", req);
            return;
        }
        chain.doFilter(req, res);
    }

    boolean permitir(String chave, int limite) {
        long minuto = System.currentTimeMillis() / 60_000;
        Janela j = contadores.compute(chave, (k, atual) ->
                atual == null || atual.inicioMinuto() != minuto ? new Janela(minuto, 1) : new Janela(minuto, atual.contagem() + 1));
        if (contadores.size() > 10_000) {
            contadores.entrySet().removeIf(e -> e.getValue().inicioMinuto() != minuto);  // limpeza simples
        }
        return j.contagem() <= limite;
    }
}
