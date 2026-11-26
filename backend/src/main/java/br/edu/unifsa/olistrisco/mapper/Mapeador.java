package br.edu.unifsa.olistrisco.mapper;

import br.edu.unifsa.olistrisco.dto.AnaliseRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.*;
import br.edu.unifsa.olistrisco.entity.*;

import java.util.List;

/**
 * Conversão entidade <-> DTO, escrita à mão (sem MapStruct) para ficar fácil de ler e explicar.
 * Regra: o controller nunca devolve entidade JPA; sempre um DTO.
 */
public final class Mapeador {

    private Mapeador() {
    }

    public static UsuarioResumo resumo(Usuario u) {
        return u == null ? null : new UsuarioResumo(u.getId(), u.getNome());
    }

    public static UsuarioResponse usuario(Usuario u) {
        return new UsuarioResponse(u.getId(), u.getNome(), u.getEmail(), u.getPapel(), u.isAtivo(), u.getCriadoEm());
    }

    /** Copia os dados da requisição para o registro (criação e atualização). */
    public static void preencher(RegistroAnalise r, AnaliseRequest q) {
        r.setCodigoPedido(q.codigoPedido() == null || q.codigoPedido().isBlank() ? null : q.codigoPedido().trim());
        r.setDataCompra(q.dataCompra());
        r.setDataEstimadaEntrega(q.dataEstimadaEntrega());
        r.setUfCliente(q.ufCliente());
        r.setUfVendedor(q.ufVendedor());
        r.setCategoriaPrincipal(q.categoriaPrincipal().trim());
        r.setQtdItens(q.qtdItens());
        r.setQtdVendedores(q.qtdVendedores());
        r.setValorProdutos(q.valorProdutos());
        r.setValorFrete(q.valorFrete());
        r.setPesoTotalG(q.pesoTotalG());
        r.setVolumeTotalCm3(q.volumeTotalCm3());
        r.setTipoPagamento(q.tipoPagamento());
        r.setParcelas(q.parcelas());
    }

    public static PredicaoResponse predicao(Predicao p, SolicitacaoRevisao ultimaRevisao) {
        return new PredicaoResponse(p.getId(), p.getRegistro().getId(), resumo(p.getUsuario()), p.getProbabilidade(),
                p.getClasse(), p.getFaixaRisco(), p.getMensagem(), p.getPrincipaisFatores(), p.getVersaoModelo(),
                p.getCriadoEm(), ultimaRevisao == null ? null : ultimaRevisao.getStatus(),
                ultimaRevisao == null ? null : ultimaRevisao.getId());
    }

    public static AnaliseResponse analise(RegistroAnalise r, PredicaoResponse ultima, List<PredicaoResponse> historico) {
        return new AnaliseResponse(r.getId(), r.getCodigoPedido(), r.getDataCompra(), r.getDataEstimadaEntrega(),
                r.getUfCliente(), r.getUfVendedor(), r.getCategoriaPrincipal(), r.getQtdItens(), r.getQtdVendedores(),
                r.getValorProdutos(), r.getValorFrete(), r.getPesoTotalG(), r.getVolumeTotalCm3(), r.getTipoPagamento(),
                r.getParcelas(), resumo(r.getResponsavel()), r.getCriadoEm(), r.getAtualizadoEm(), ultima, historico);
    }

    public static RevisaoResponse revisao(SolicitacaoRevisao s) {
        Predicao p = s.getPredicao();
        return new RevisaoResponse(s.getId(), p.getId(), p.getRegistro().getId(), p.getFaixaRisco(), p.getProbabilidade(),
                resumo(s.getSolicitante()), s.getMotivo(), s.getStatus(), resumo(s.getRevisor()), s.getDecisao(),
                s.getFaixaRevisada(), s.getJustificativa(), s.getCriadoEm(), s.getPrazoLimite(), s.getDecididoEm(),
                s.isAtrasada());
    }

    public static AuditoriaResponse auditoria(LogAuditoria l) {
        return new AuditoriaResponse(l.getId(), l.getUsuarioId(), l.getEmail(), l.getAcao(), l.getRecurso(),
                l.getRecursoId(), l.getIp(), l.isSucesso(), l.getDetalhe(), l.getCriadoEm());
    }
}
