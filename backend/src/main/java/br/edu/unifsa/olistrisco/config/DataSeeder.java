package br.edu.unifsa.olistrisco.config;

import br.edu.unifsa.olistrisco.entity.Papel;
import br.edu.unifsa.olistrisco.entity.Usuario;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Cria os usuários de TESTE (um operador e um gestor) na primeira subida, se ainda não existirem.
 * As credenciais vêm do .env (documentadas só no .env.example) — nunca escritas no código nem
 * numa migração. A senha é gravada como hash BCrypt.
 */
@Component
public class DataSeeder implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DataSeeder.class);
    private final UsuarioRepository usuarios;
    private final PasswordEncoder encoder;
    private final AppProperties props;

    public DataSeeder(UsuarioRepository usuarios, PasswordEncoder encoder, AppProperties props) {
        this.usuarios = usuarios;
        this.encoder = encoder;
        this.props = props;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        criar(props.seed().operador(), Papel.OPERADOR);
        criar(props.seed().gestor(), Papel.GESTOR);
    }

    private void criar(AppProperties.Seed.Conta c, Papel papel) {
        if (c == null || c.email() == null || c.email().isBlank() || c.senha() == null || c.senha().isBlank()) {
            return;
        }
        if (usuarios.existsByEmailIgnoreCase(c.email())) {
            return;
        }
        usuarios.save(new Usuario(c.nome(), c.email().toLowerCase(), encoder.encode(c.senha()), papel));
        log.info("Usuário de teste criado: {} ({})", c.email(), papel);
    }
}
