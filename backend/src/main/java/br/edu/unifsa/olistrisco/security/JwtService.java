package br.edu.unifsa.olistrisco.security;

import br.edu.unifsa.olistrisco.config.AppProperties;
import br.edu.unifsa.olistrisco.entity.Usuario;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;
import org.springframework.stereotype.Service;

import javax.crypto.SecretKey;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.Optional;

/**
 * Geração e validação do JWT de acesso.
 *
 * Como funciona: o token tem 3 partes (cabeçalho.payload.assinatura) em Base64. O payload leva
 * quem é o usuário (sub = id, email, papel) e quando expira (exp). A assinatura é um HMAC-SHA256
 * do cabeçalho+payload com o segredo JWT_SECRET, que só o servidor conhece. Se alguém alterar o
 * papel de OPERADOR para GESTOR no payload, a assinatura deixa de bater e o token é rejeitado.
 * O servidor não guarda sessão (stateless): cada requisição traz o token.
 */
@Service
public class JwtService {

    private static final String EMISSOR = "olist-risco-backend";
    private final SecretKey chave;
    private final Duration validade;

    public JwtService(AppProperties props) {
        byte[] bytes = Decoders.BASE64.decode(props.jwt().secret());
        if (bytes.length < 32) {
            throw new IllegalStateException("JWT_SECRET precisa ter pelo menos 32 bytes (256 bits) em Base64");
        }
        this.chave = Keys.hmacShaKeyFor(bytes);
        this.validade = Duration.ofMinutes(props.jwt().expiracaoMinutos());
    }

    public String gerar(Usuario u) {
        Instant agora = Instant.now();
        return Jwts.builder()
                .issuer(EMISSOR)
                .subject(String.valueOf(u.getId()))
                .claim("email", u.getEmail())
                .claim("nome", u.getNome())
                .claim("papel", u.getPapel().name())
                .issuedAt(Date.from(agora))
                .expiration(Date.from(agora.plus(validade)))
                .signWith(chave, Jwts.SIG.HS256)
                .compact();
    }

    public long validadeEmSegundos() {
        return validade.toSeconds();
    }

    /** Devolve as claims se o token for válido (assinatura, emissor e expiração); vazio caso contrário. */
    public Optional<Claims> validar(String token) {
        try {
            return Optional.of(Jwts.parser().verifyWith(chave).requireIssuer(EMISSOR).build()
                    .parseSignedClaims(token).getPayload());
        } catch (JwtException | IllegalArgumentException e) {
            return Optional.empty();
        }
    }
}
