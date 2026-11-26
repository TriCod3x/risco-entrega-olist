package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.dto.Requisicoes.UsuarioAtualizarRequest;
import br.edu.unifsa.olistrisco.dto.Requisicoes.UsuarioCriarRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.UsuarioResponse;
import br.edu.unifsa.olistrisco.entity.Usuario;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.mapper.Mapeador;
import br.edu.unifsa.olistrisco.repository.RefreshTokenRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import org.springframework.data.domain.Pageable;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Gestão de usuários (extra 20) — só GESTOR (garantido na SecurityConfig e no controller). */
@Service
public class UsuarioService {

    private final UsuarioRepository repo;
    private final RefreshTokenRepository refreshTokens;
    private final PasswordEncoder encoder;
    private final AuditoriaService auditoria;

    public UsuarioService(UsuarioRepository repo, RefreshTokenRepository refreshTokens, PasswordEncoder encoder,
                          AuditoriaService auditoria) {
        this.repo = repo;
        this.refreshTokens = refreshTokens;
        this.encoder = encoder;
        this.auditoria = auditoria;
    }

    @Transactional(readOnly = true)
    public Pagina<UsuarioResponse> listar(Pageable pageable) {
        return Pagina.de(repo.findAll(pageable).map(Mapeador::usuario));
    }

    @Transactional(readOnly = true)
    public UsuarioResponse buscar(Long id) {
        return Mapeador.usuario(carregar(id));
    }

    @Transactional
    public UsuarioResponse criar(UsuarioCriarRequest req) {
        String email = req.email().trim().toLowerCase();
        if (repo.existsByEmailIgnoreCase(email)) {
            throw new ApiException.Conflito("Já existe um usuário com este e-mail");
        }
        Usuario u = repo.save(new Usuario(req.nome().trim(), email, encoder.encode(req.senha()), req.papel()));
        auditoria.registrar("CRIAR_USUARIO", "usuario", u.getId(), true, "papel=" + u.getPapel());
        return Mapeador.usuario(u);
    }

    @Transactional
    public UsuarioResponse atualizar(Long id, UsuarioAtualizarRequest req, UsuarioAutenticado atual) {
        Usuario u = carregar(id);
        if (u.getId().equals(atual.id()) && (!req.ativo() || req.papel() != u.getPapel())) {
            throw new ApiException.RegraNegocio("Você não pode desativar nem rebaixar o seu próprio usuário");
        }
        u.setNome(req.nome().trim());
        u.setPapel(req.papel());
        u.setAtivo(req.ativo());
        if (req.senha() != null && !req.senha().isBlank()) {
            u.setSenhaHash(encoder.encode(req.senha()));
            refreshTokens.revogarTodosDoUsuario(u.getId());
        }
        if (!u.isAtivo()) {
            refreshTokens.revogarTodosDoUsuario(u.getId());
        }
        auditoria.registrar("ATUALIZAR_USUARIO", "usuario", u.getId(), true, "papel=" + u.getPapel() + " ativo=" + u.isAtivo());
        return Mapeador.usuario(u);
    }

    /** DELETE = desativação (o usuário continua nas trilhas de auditoria e no histórico). */
    @Transactional
    public void desativar(Long id, UsuarioAutenticado atual) {
        Usuario u = carregar(id);
        if (u.getId().equals(atual.id())) {
            throw new ApiException.RegraNegocio("Você não pode desativar o seu próprio usuário");
        }
        u.setAtivo(false);
        refreshTokens.revogarTodosDoUsuario(u.getId());
        auditoria.registrar("DESATIVAR_USUARIO", "usuario", u.getId(), true, null);
    }

    Usuario carregar(Long id) {
        return repo.findById(id).orElseThrow(() -> new ApiException.RecursoNaoEncontrado("Usuário", id));
    }
}
