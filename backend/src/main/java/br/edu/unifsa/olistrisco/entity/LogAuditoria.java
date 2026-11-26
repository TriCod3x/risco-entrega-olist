package br.edu.unifsa.olistrisco.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.Immutable;

import java.time.Instant;

/** Log de acesso/operações. Append-only: @Immutable aqui e trigger no PostgreSQL. */
@Entity
@Immutable
@Table(name = "log_auditoria")
public class LogAuditoria {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "usuario_id")
    private Long usuarioId;

    @Column(length = 160)
    private String email;

    @Column(nullable = false, length = 40)
    private String acao;

    @Column(length = 40)
    private String recurso;

    @Column(name = "recurso_id")
    private Long recursoId;

    @Column(length = 64)
    private String ip;

    @Column(nullable = false)
    private boolean sucesso;

    @Column(length = 300)
    private String detalhe;

    @Column(name = "criado_em", nullable = false)
    private Instant criadoEm;

    protected LogAuditoria() {
    }

    public LogAuditoria(Long usuarioId, String email, String acao, String recurso, Long recursoId,
                        String ip, boolean sucesso, String detalhe) {
        this.usuarioId = usuarioId;
        this.email = email;
        this.acao = acao;
        this.recurso = recurso;
        this.recursoId = recursoId;
        this.ip = ip;
        this.sucesso = sucesso;
        this.detalhe = detalhe;
        this.criadoEm = Instant.now();
    }

    public Long getId() { return id; }
    public Long getUsuarioId() { return usuarioId; }
    public String getEmail() { return email; }
    public String getAcao() { return acao; }
    public String getRecurso() { return recurso; }
    public Long getRecursoId() { return recursoId; }
    public String getIp() { return ip; }
    public boolean isSucesso() { return sucesso; }
    public String getDetalhe() { return detalhe; }
    public Instant getCriadoEm() { return criadoEm; }
}
