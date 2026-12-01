package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.config.AppProperties;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RevisaoDecisaoRequest;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RevisaoRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.RevisaoResponse;
import br.edu.unifsa.olistrisco.entity.*;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.mapper.Mapeador;
import br.edu.unifsa.olistrisco.repository.SolicitacaoRevisaoRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

/**
 * Revisão humana de decisão automatizada (LGPD art. 20):
 *  - qualquer usuário pode pedir revisão de uma predição que ele enxerga;
 *  - só pode haver UMA revisão em aberto por predição (409 se já existir);
 *  - prazo de 15 dias (app.revisao.prazo-dias);
 *  - só GESTOR decide, e não pode decidir uma revisão que ele mesmo pediu nem de uma
 *    análise/predição que ele mesmo fez (422);
 *  - a predição original nunca é alterada: a decisão fica registrada na revisão.
 */
@Service
public class RevisaoService {

    private static final List<StatusRevisao> EM_ABERTO = List.of(StatusRevisao.PENDENTE, StatusRevisao.EM_ANALISE);
    private final SolicitacaoRevisaoRepository repo;
    private final PredicaoService predicoes;
    private final UsuarioRepository usuarios;
    private final AuditoriaService auditoria;
    private final Duration prazo;

    public RevisaoService(SolicitacaoRevisaoRepository repo, PredicaoService predicoes, UsuarioRepository usuarios,
                          AuditoriaService auditoria, AppProperties props) {
        this.repo = repo;
        this.predicoes = predicoes;
        this.usuarios = usuarios;
        this.auditoria = auditoria;
        this.prazo = Duration.ofDays(props.revisao().prazoDias());
    }

    @Transactional
    public RevisaoResponse solicitar(Long predicaoId, RevisaoRequest req, UsuarioAutenticado atual) {
        Predicao p = predicoes.carregarVisivel(predicaoId, atual);
        if (repo.existsByPredicaoIdAndStatusIn(p.getId(), EM_ABERTO)) {
            throw new ApiException.Conflito("Já existe uma revisão em aberto para esta predição");
        }
        SolicitacaoRevisao s = repo.save(new SolicitacaoRevisao(p, usuarios.getReferenceById(atual.id()),
                req.motivo().trim(), Instant.now().plus(prazo)));
        auditoria.registrar("SOLICITAR_REVISAO", "predicao", p.getId(), true, "revisao=" + s.getId());
        return Mapeador.revisao(s);
    }

    @Transactional(readOnly = true)
    public Pagina<RevisaoResponse> listar(UsuarioAutenticado atual, StatusRevisao status, Pageable pageable) {
        Page<SolicitacaoRevisao> pagina;
        if (atual.isGestor()) {
            pagina = status == null ? repo.findAll(pageable) : repo.findByStatus(status, pageable);
        } else {
            pagina = status == null ? repo.findBySolicitanteId(atual.id(), pageable)
                    : repo.findBySolicitanteIdAndStatus(atual.id(), status, pageable);
        }
        return Pagina.de(pagina.map(Mapeador::revisao));
    }

    @Transactional(readOnly = true)
    public RevisaoResponse buscar(Long id, UsuarioAutenticado atual) {
        SolicitacaoRevisao s = carregar(id);
        if (!atual.isGestor() && !s.getSolicitante().getId().equals(atual.id())) {
            throw new ApiException.RecursoNaoEncontrado("Revisão", id);
        }
        return Mapeador.revisao(s);
    }

    @Transactional
    public RevisaoResponse decidir(Long id, RevisaoDecisaoRequest req, UsuarioAutenticado gestor) {
        SolicitacaoRevisao s = carregar(id);
        if (!s.isEmAberto()) {
            throw new ApiException.Conflito("Esta revisão já foi concluída");
        }
        if (s.getSolicitante().getId().equals(gestor.id())) {
            throw new ApiException.RegraNegocio("A revisão deve ser analisada por um gestor diferente de quem a solicitou");
        }
        Predicao p = s.getPredicao();
        if (p.getUsuario().getId().equals(gestor.id()) || p.getRegistro().getResponsavel().getId().equals(gestor.id())) {
            throw new ApiException.RegraNegocio("A revisão deve ser analisada por um gestor diferente de quem fez a análise");
        }
        if (req.status() == StatusRevisao.PENDENTE) {
            throw new ApiException.RegraNegocio("Use EM_ANALISE ou CONCLUIDA");
        }
        s.setRevisor(usuarios.getReferenceById(gestor.id()));
        s.setStatus(req.status());
        if (req.justificativa() != null) {
            s.setJustificativa(req.justificativa().trim());
        }
        if (req.status() == StatusRevisao.CONCLUIDA) {
            s.setDecisao(req.decisao());
            s.setFaixaRevisada(req.decisao() == DecisaoRevisao.ALTERADA ? req.faixaRevisada() : null);
            s.setDecididoEm(Instant.now());
        }
        auditoria.registrar("DECIDIR_REVISAO", "revisao", s.getId(), true,
                "status=" + s.getStatus() + (s.getDecisao() == null ? "" : " decisao=" + s.getDecisao()));
        return Mapeador.revisao(s);
    }

    private SolicitacaoRevisao carregar(Long id) {
        return repo.findById(id).orElseThrow(() -> new ApiException.RecursoNaoEncontrado("Revisão", id));
    }
}
