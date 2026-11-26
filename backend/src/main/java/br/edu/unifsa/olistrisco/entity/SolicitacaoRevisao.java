package br.edu.unifsa.olistrisco.entity;

import jakarta.persistence.*;

import java.time.Instant;

/**
 * Pedido de revisão humana de uma predição (LGPD art. 20). A predição original NÃO muda:
 * a revisão é um registro novo ligado a ela, com quem pediu, quem decidiu, quando e por quê.
 */
@Entity
@Table(name = "solicitacao_revisao")
public class SolicitacaoRevisao {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "predicao_id", nullable = false, updatable = false)
    private Predicao predicao;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "solicitante_id", nullable = false, updatable = false)
    private Usuario solicitante;

    @Column(nullable = false, length = 1000, updatable = false)
    private String motivo;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private StatusRevisao status = StatusRevisao.PENDENTE;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "revisor_id")
    private Usuario revisor;

    @Enumerated(EnumType.STRING)
    @Column(length = 20)
    private DecisaoRevisao decisao;

    @Enumerated(EnumType.STRING)
    @Column(name = "faixa_revisada", length = 10)
    private FaixaRisco faixaRevisada;

    @Column(length = 1000)
    private String justificativa;

    @Column(name = "criado_em", nullable = false, updatable = false)
    private Instant criadoEm;

    @Column(name = "prazo_limite", nullable = false, updatable = false)
    private Instant prazoLimite;

    @Column(name = "decidido_em")
    private Instant decididoEm;

    protected SolicitacaoRevisao() {
    }

    public SolicitacaoRevisao(Predicao predicao, Usuario solicitante, String motivo, Instant prazoLimite) {
        this.predicao = predicao;
        this.solicitante = solicitante;
        this.motivo = motivo;
        this.prazoLimite = prazoLimite;
    }

    @PrePersist
    void aoCriar() {
        criadoEm = Instant.now();
    }

    public boolean isEmAberto() {
        return status != StatusRevisao.CONCLUIDA;
    }

    public boolean isAtrasada() {
        return isEmAberto() && Instant.now().isAfter(prazoLimite);
    }

    public Long getId() { return id; }
    public Predicao getPredicao() { return predicao; }
    public Usuario getSolicitante() { return solicitante; }
    public String getMotivo() { return motivo; }
    public StatusRevisao getStatus() { return status; }
    public void setStatus(StatusRevisao status) { this.status = status; }
    public Usuario getRevisor() { return revisor; }
    public void setRevisor(Usuario revisor) { this.revisor = revisor; }
    public DecisaoRevisao getDecisao() { return decisao; }
    public void setDecisao(DecisaoRevisao decisao) { this.decisao = decisao; }
    public FaixaRisco getFaixaRevisada() { return faixaRevisada; }
    public void setFaixaRevisada(FaixaRisco faixaRevisada) { this.faixaRevisada = faixaRevisada; }
    public String getJustificativa() { return justificativa; }
    public void setJustificativa(String justificativa) { this.justificativa = justificativa; }
    public Instant getCriadoEm() { return criadoEm; }
    public Instant getPrazoLimite() { return prazoLimite; }
    public Instant getDecididoEm() { return decididoEm; }
    public void setDecididoEm(Instant decididoEm) { this.decididoEm = decididoEm; }
}
