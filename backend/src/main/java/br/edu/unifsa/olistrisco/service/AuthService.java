package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.config.AppProperties;
import br.edu.unifsa.olistrisco.dto.Requisicoes.LoginRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.TokenResponse;
import br.edu.unifsa.olistrisco.entity.RefreshToken;
import br.edu.unifsa.olistrisco.entity.Usuario;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.mapper.Mapeador;
import br.edu.unifsa.olistrisco.repository.RefreshTokenRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.security.JwtService;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;

/**
 * Login com e-mail e senha -> JWT de acesso (curto) + refresh token (longo, rotativo).
 * Mensagem de erro é a MESMA para e-mail inexistente e senha errada (não revela quais e-mails
 * existem), e o tempo de resposta também é parecido (comparamos com um hash falso).
 */
@Service
public class AuthService {

    private final String hashFalso;  // hash BCrypt de um valor aleatório: iguala o tempo do login
    private final UsuarioRepository usuarios;
    private final RefreshTokenRepository refreshTokens;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final AuditoriaService auditoria;
    private final Duration validadeRefresh;
    private final SecureRandom random = new SecureRandom();

    public AuthService(UsuarioRepository usuarios, RefreshTokenRepository refreshTokens, PasswordEncoder encoder,
                       JwtService jwt, AuditoriaService auditoria, AppProperties props) {
        this.usuarios = usuarios;
        this.refreshTokens = refreshTokens;
        this.encoder = encoder;
        this.jwt = jwt;
        this.auditoria = auditoria;
        this.validadeRefresh = Duration.ofDays(props.jwt().refreshExpiracaoDias());
        this.hashFalso = encoder.encode(java.util.UUID.randomUUID().toString());
    }

    @Transactional
    public TokenResponse login(LoginRequest req) {
        String email = req.email().trim().toLowerCase();
        Usuario u = usuarios.findByEmailIgnoreCase(email).orElse(null);
        boolean senhaOk = encoder.matches(req.senha(), u == null ? hashFalso : u.getSenhaHash());
        if (u == null || !senhaOk || !u.isAtivo()) {
            auditoria.registrarLogin(u == null ? null : u.getId(), email, false,
                    u == null ? "e-mail não cadastrado" : !u.isAtivo() ? "usuário inativo" : "senha incorreta");
            throw new ApiException.NaoAutenticado("E-mail ou senha inválidos");
        }
        auditoria.registrarLogin(u.getId(), email, true, null);
        return emitir(u);
    }

    /** Troca um refresh token válido por um par novo; o antigo é revogado (rotação). */
    @Transactional
    public TokenResponse renovar(String refreshToken) {
        RefreshToken atual = refreshTokens.findByTokenHash(sha256(refreshToken))
                .filter(RefreshToken::isValido)
                .orElseThrow(() -> new ApiException.NaoAutenticado("Refresh token inválido ou expirado"));
        Usuario u = atual.getUsuario();
        if (!u.isAtivo()) {
            throw new ApiException.NaoAutenticado("Usuário inativo");
        }
        atual.revogar();
        return emitir(u);
    }

    @Transactional
    public void logout(String refreshToken) {
        refreshTokens.findByTokenHash(sha256(refreshToken)).ifPresent(RefreshToken::revogar);
    }

    private TokenResponse emitir(Usuario u) {
        byte[] bytes = new byte[32];
        random.nextBytes(bytes);
        String refresh = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        refreshTokens.save(new RefreshToken(u, sha256(refresh), Instant.now().plus(validadeRefresh)));
        return new TokenResponse(jwt.gerar(u), refresh, "Bearer", jwt.validadeEmSegundos(), Mapeador.usuario(u));
    }

    static String sha256(String valor) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(valor.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
