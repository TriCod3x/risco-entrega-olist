package br.edu.unifsa.olistrisco.security;

import br.edu.unifsa.olistrisco.entity.Papel;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.List;

/**
 * Lê "Authorization: Bearer <jwt>", valida e coloca o usuário no contexto de segurança.
 * Token ausente/inválido: segue sem autenticação, e o Spring Security responde 401 nas rotas
 * protegidas. Também confere no banco se o usuário continua ATIVO (um gestor pode desativar
 * alguém e o token antigo deixa de valer na hora).
 */
@Component
public class JwtAuthFilter extends OncePerRequestFilter {

    private final JwtService jwt;
    private final UsuarioRepository usuarios;

    public JwtAuthFilter(JwtService jwt, UsuarioRepository usuarios) {
        this.jwt = jwt;
        this.usuarios = usuarios;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        String header = req.getHeader(HttpHeaders.AUTHORIZATION);
        if (header != null && header.startsWith("Bearer ")) {
            jwt.validar(header.substring(7).trim()).ifPresent(this::autenticar);
        }
        chain.doFilter(req, res);
    }

    private void autenticar(Claims c) {
        Long id = Long.valueOf(c.getSubject());
        usuarios.findById(id).filter(u -> u.isAtivo()).ifPresent(u -> {
            // o papel vem do BANCO (fonte da verdade), não só do token
            Papel papel = u.getPapel();
            var principal = new UsuarioAutenticado(u.getId(), u.getEmail(), u.getNome(), papel);
            var auth = new UsernamePasswordAuthenticationToken(principal, null,
                    List.of(new SimpleGrantedAuthority("ROLE_" + papel.name())));
            SecurityContextHolder.getContext().setAuthentication(auth);
        });
    }
}
