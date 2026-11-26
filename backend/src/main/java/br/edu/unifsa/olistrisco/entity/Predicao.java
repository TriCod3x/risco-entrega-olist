package br.edu.unifsa.olistrisco.entity;

import br.edu.unifsa.olistrisco.dto.FatorDto;
import jakarta.persistence.*;
import org.hibernate.annotations.Immutable;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;

/**
 * Uma execução do modelo. HISTÓRICO IMUTÁVEL:
 *  - @Immutable: o Hibernate nunca gera UPDATE para esta entidade;
 *  - não há setters nem endpoint de alteração/exclusão;
 *  - no PostgreSQL, um trigger (db/postgres/V2) recusa UPDATE e DELETE.
 * Nova execução = nova linha.
 */
@Entity
@Immutable
@Table(name = "predicao")
public class Predicao {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "registro_id", nullable = false, updatable = false)
    private RegistroAnalise registro;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "usuario_id", nullable = false, updatable = false)
    private Usuario usuario;

    @Column(nullable = false, precision = 6, scale = 4, updatable = false)
    private BigDecimal probabilidade;

    @Column(nullable = false, updatable = false)
    private Integer classe;

    @Enumerated(EnumType.STRING)
    @Column(name = "faixa_risco", nullable = false, length = 10, updatable = false)
    private FaixaRisco faixaRisco;

    @Column(nullable = false, length = 200, updatable = false)
    private String mensagem;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "principais_fatores", nullable = false, updatable = false)
    private List<FatorDto> principaisFatores;

    /** Cópia exata da entrada enviada ao modelo: se o registro for editado depois, a predição antiga
     *  continua mostrando com quais dados foi feita (linhagem / auditoria). */
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "entrada", nullable = false, updatable = false)
    private Map<String, Object> entrada;

    @Column(name = "versao_modelo", nullable = false, length = 40, updatable = false)
    private String versaoModelo;

    @Column(name = "criado_em", nullable = false, updatable = false)
    private Instant criadoEm;

    protected Predicao() {
    }

    public Predicao(RegistroAnalise registro, Usuario usuario, BigDecimal probabilidade, int classe,
                    FaixaRisco faixaRisco, String mensagem, List<FatorDto> principaisFatores,
                    Map<String, Object> entrada, String versaoModelo) {
        this.entrada = Map.copyOf(entrada);
        this.registro = registro;
        this.usuario = usuario;
        this.probabilidade = probabilidade;
        this.classe = classe;
        this.faixaRisco = faixaRisco;
        this.mensagem = mensagem;
        this.principaisFatores = List.copyOf(principaisFatores);
        this.versaoModelo = versaoModelo;
    }

    @PrePersist
    void aoCriar() {
        criadoEm = Instant.now();
    }

    public Long getId() { return id; }
    public RegistroAnalise getRegistro() { return registro; }
    public Usuario getUsuario() { return usuario; }
    public BigDecimal getProbabilidade() { return probabilidade; }
    public Integer getClasse() { return classe; }
    public FaixaRisco getFaixaRisco() { return faixaRisco; }
    public String getMensagem() { return mensagem; }
    public List<FatorDto> getPrincipaisFatores() { return principaisFatores; }
    public Map<String, Object> getEntrada() { return entrada; }
    public String getVersaoModelo() { return versaoModelo; }
    public Instant getCriadoEm() { return criadoEm; }
}
