package br.edu.unifsa.olistrisco.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

/**
 * Registro de análise: os dados do pedido submetido, no formato original que o modelo recebe.
 * N registros para 1 usuário (o responsável). 1 registro para N predições (histórico).
 * Exclusão é LÓGICA (soft delete): excluidoEm preenchido; as predições continuam no histórico.
 */
@Entity
@Table(name = "registro_analise")
public class RegistroAnalise {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "usuario_id", nullable = false)
    private Usuario responsavel;

    @Column(name = "codigo_pedido", length = 40)
    private String codigoPedido;

    @Column(name = "data_compra", nullable = false)
    private LocalDateTime dataCompra;

    @Column(name = "data_estimada_entrega", nullable = false)
    private LocalDate dataEstimadaEntrega;

    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.CHAR)
    @Column(name = "uf_cliente", nullable = false, length = 2)
    private Uf ufCliente;

    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.CHAR)
    @Column(name = "uf_vendedor", nullable = false, length = 2)
    private Uf ufVendedor;

    @Column(name = "categoria_principal", nullable = false, length = 80)
    private String categoriaPrincipal;

    @Column(name = "qtd_itens", nullable = false)
    private Integer qtdItens;

    @Column(name = "qtd_vendedores", nullable = false)
    private Integer qtdVendedores;

    @Column(name = "valor_produtos", nullable = false, precision = 12, scale = 2)
    private BigDecimal valorProdutos;

    @Column(name = "valor_frete", nullable = false, precision = 12, scale = 2)
    private BigDecimal valorFrete;

    @Column(name = "peso_total_g", nullable = false, precision = 12, scale = 2)
    private BigDecimal pesoTotalG;

    @Column(name = "volume_total_cm3", nullable = false, precision = 14, scale = 2)
    private BigDecimal volumeTotalCm3;

    @Column(name = "tipo_pagamento", nullable = false, length = 20)
    private TipoPagamento tipoPagamento;

    @Column(nullable = false)
    private Integer parcelas;

    @Column(name = "criado_em", nullable = false, updatable = false)
    private Instant criadoEm;

    @Column(name = "atualizado_em", nullable = false)
    private Instant atualizadoEm;

    @Column(name = "excluido_em")
    private Instant excluidoEm;

    @OneToMany(mappedBy = "registro")
    @OrderBy("criadoEm DESC, id DESC")
    private List<Predicao> predicoes = new ArrayList<>();

    @PrePersist
    void aoCriar() {
        criadoEm = atualizadoEm = Instant.now();
    }

    @PreUpdate
    void aoAtualizar() {
        atualizadoEm = Instant.now();
    }

    public boolean isExcluido() {
        return excluidoEm != null;
    }

    public Long getId() { return id; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario responsavel) { this.responsavel = responsavel; }
    public String getCodigoPedido() { return codigoPedido; }
    public void setCodigoPedido(String codigoPedido) { this.codigoPedido = codigoPedido; }
    public LocalDateTime getDataCompra() { return dataCompra; }
    public void setDataCompra(LocalDateTime dataCompra) { this.dataCompra = dataCompra; }
    public LocalDate getDataEstimadaEntrega() { return dataEstimadaEntrega; }
    public void setDataEstimadaEntrega(LocalDate d) { this.dataEstimadaEntrega = d; }
    public Uf getUfCliente() { return ufCliente; }
    public void setUfCliente(Uf ufCliente) { this.ufCliente = ufCliente; }
    public Uf getUfVendedor() { return ufVendedor; }
    public void setUfVendedor(Uf ufVendedor) { this.ufVendedor = ufVendedor; }
    public String getCategoriaPrincipal() { return categoriaPrincipal; }
    public void setCategoriaPrincipal(String c) { this.categoriaPrincipal = c; }
    public Integer getQtdItens() { return qtdItens; }
    public void setQtdItens(Integer qtdItens) { this.qtdItens = qtdItens; }
    public Integer getQtdVendedores() { return qtdVendedores; }
    public void setQtdVendedores(Integer qtdVendedores) { this.qtdVendedores = qtdVendedores; }
    public BigDecimal getValorProdutos() { return valorProdutos; }
    public void setValorProdutos(BigDecimal valorProdutos) { this.valorProdutos = valorProdutos; }
    public BigDecimal getValorFrete() { return valorFrete; }
    public void setValorFrete(BigDecimal valorFrete) { this.valorFrete = valorFrete; }
    public BigDecimal getPesoTotalG() { return pesoTotalG; }
    public void setPesoTotalG(BigDecimal pesoTotalG) { this.pesoTotalG = pesoTotalG; }
    public BigDecimal getVolumeTotalCm3() { return volumeTotalCm3; }
    public void setVolumeTotalCm3(BigDecimal volumeTotalCm3) { this.volumeTotalCm3 = volumeTotalCm3; }
    public TipoPagamento getTipoPagamento() { return tipoPagamento; }
    public void setTipoPagamento(TipoPagamento tipoPagamento) { this.tipoPagamento = tipoPagamento; }
    public Integer getParcelas() { return parcelas; }
    public void setParcelas(Integer parcelas) { this.parcelas = parcelas; }
    public Instant getCriadoEm() { return criadoEm; }
    public Instant getAtualizadoEm() { return atualizadoEm; }
    public Instant getExcluidoEm() { return excluidoEm; }
    public void setExcluidoEm(Instant excluidoEm) { this.excluidoEm = excluidoEm; }
    public List<Predicao> getPredicoes() { return predicoes; }
}
