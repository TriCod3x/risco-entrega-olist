package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.PredicaoResponse;
import br.edu.unifsa.olistrisco.entity.*;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.mapper.Mapeador;
import br.edu.unifsa.olistrisco.repository.PredicaoRepository;
import br.edu.unifsa.olistrisco.repository.SolicitacaoRevisaoRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import jakarta.persistence.criteria.JoinType;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.*;
import java.util.stream.Collectors;

/**
 * Execução do modelo e consulta ao histórico IMUTÁVEL de predições.
 * Este serviço só INSERE predições; não existe método que altere ou apague uma.
 */
@Service
public class PredicaoService {

    private final PredicaoRepository repo;
    private final SolicitacaoRevisaoRepository revisoes;
    private final UsuarioRepository usuarios;
    private final ModeloClient modelo;
    private final AuditoriaService auditoria;

    public PredicaoService(PredicaoRepository repo, SolicitacaoRevisaoRepository revisoes, UsuarioRepository usuarios,
                           ModeloClient modelo, AuditoriaService auditoria) {
        this.repo = repo;
        this.revisoes = revisoes;
        this.usuarios = usuarios;
        this.modelo = modelo;
        this.auditoria = auditoria;
    }

    /** Chama o model-service e grava uma NOVA linha no histórico (nunca sobrescreve). */
    @Transactional
    public Predicao executar(RegistroAnalise registro, Usuario usuario) {
        Map<String, Object> entrada = ModeloClient.entradaDoModelo(registro);
        ModeloClient.RespostaModelo r = modelo.prever(entrada);
        Predicao p = repo.save(new Predicao(registro, usuario,
                r.probabilidade().setScale(4, RoundingMode.HALF_UP), r.classe(), FaixaRisco.doModelo(r.faixaRisco()),
                r.mensagem(), r.principaisFatores(), entrada, r.versaoModelo()));
        auditoria.registrar("PREDICAO", "registro_analise", registro.getId(), true,
                "predicao=" + p.getId() + " faixa=" + p.getFaixaRisco() + " versao=" + p.getVersaoModelo());
        return p;
    }

    /**
     * Histórico com filtros (extra 11). O OPERADOR só vê as predições dos próprios registros
     * (o filtro é aplicado AQUI, no servidor, qualquer que seja o parâmetro enviado).
     */
    @Transactional(readOnly = true)
    public Pagina<PredicaoResponse> listar(UsuarioAutenticado atual, LocalDate inicio, LocalDate fim, Long usuarioId,
                                          FaixaRisco faixa, Boolean comRevisao, Pageable pageable) {
        Specification<Predicao> spec = filtro(inicio, fim, faixa, comRevisao);
        if (atual.isGestor()) {
            if (usuarioId != null) {
                spec = spec.and((r, q, cb) -> cb.equal(r.get("usuario").get("id"), usuarioId));
            }
        } else {
            spec = spec.and(doOperador(atual.id()));
        }
        return Pagina.de(paginaComRevisao(repo.findAll(spec, pageable)));
    }

    /** Predições feitas por um usuário (consulta relacionada; só GESTOR chega aqui). */
    @Transactional(readOnly = true)
    public Pagina<PredicaoResponse> doUsuario(Long usuarioId, Pageable pageable) {
        if (!usuarios.existsById(usuarioId)) {
            throw new ApiException.RecursoNaoEncontrado("Usuário", usuarioId);
        }
        Specification<Predicao> spec = (r, q, cb) -> cb.equal(r.get("usuario").get("id"), usuarioId);
        return Pagina.de(paginaComRevisao(repo.findAll(spec, pageable)));
    }

    @Transactional(readOnly = true)
    public PredicaoResponse buscar(Long id, UsuarioAutenticado atual) {
        Predicao p = carregarVisivel(id, atual);
        return Mapeador.predicao(p, ultimaRevisao(List.of(p.getId())).get(p.getId()));
    }

    @Transactional(readOnly = true)
    public List<PredicaoResponse> doRegistro(Long registroId) {
        List<Predicao> lista = repo.findByRegistroIdOrderByCriadoEmDescIdDesc(registroId);
        Map<Long, SolicitacaoRevisao> rev = ultimaRevisao(lista.stream().map(Predicao::getId).toList());
        return lista.stream().map(p -> Mapeador.predicao(p, rev.get(p.getId()))).toList();
    }

    /** Predição visível para o usuário: gestor vê todas; operador só as dos próprios registros ativos. */
    Predicao carregarVisivel(Long id, UsuarioAutenticado atual) {
        Predicao p = repo.findById(id).orElseThrow(() -> new ApiException.RecursoNaoEncontrado("Predição", id));
        if (!atual.isGestor()) {
            RegistroAnalise r = p.getRegistro();
            if (r.isExcluido() || !r.getResponsavel().getId().equals(atual.id())) {
                throw new ApiException.RecursoNaoEncontrado("Predição", id);
            }
        }
        return p;
    }

    // ------------------------------------------------------------------------------ auxiliares
    private Page<PredicaoResponse> paginaComRevisao(Page<Predicao> pagina) {
        Map<Long, SolicitacaoRevisao> rev = ultimaRevisao(pagina.getContent().stream().map(Predicao::getId).toList());
        return pagina.map(p -> Mapeador.predicao(p, rev.get(p.getId())));
    }

    private Map<Long, SolicitacaoRevisao> ultimaRevisao(Collection<Long> predicaoIds) {
        if (predicaoIds.isEmpty()) return Map.of();
        return revisoes.findByPredicaoIdInOrderByCriadoEmDesc(predicaoIds).stream()
                .collect(Collectors.toMap(s -> s.getPredicao().getId(), s -> s, (maisRecente, antiga) -> maisRecente));
    }

    static Specification<Predicao> doOperador(Long usuarioId) {
        return (r, q, cb) -> {
            var registro = r.join("registro", JoinType.INNER);
            return cb.and(cb.equal(registro.get("responsavel").get("id"), usuarioId), cb.isNull(registro.get("excluidoEm")));
        };
    }

    static Specification<Predicao> filtro(LocalDate inicio, LocalDate fim, FaixaRisco faixa, Boolean comRevisao) {
        Specification<Predicao> spec = (r, q, cb) -> cb.conjunction();
        if (inicio != null) {
            spec = spec.and((r, q, cb) -> cb.greaterThanOrEqualTo(r.get("criadoEm"), inicio.atStartOfDay().toInstant(ZoneOffset.UTC)));
        }
        if (fim != null) {
            spec = spec.and((r, q, cb) -> cb.lessThan(r.get("criadoEm"), fim.plusDays(1).atStartOfDay().toInstant(ZoneOffset.UTC)));
        }
        if (faixa != null) {
            spec = spec.and((r, q, cb) -> cb.equal(r.get("faixaRisco"), faixa));
        }
        if (Boolean.TRUE.equals(comRevisao)) {
            spec = spec.and((r, q, cb) -> {
                var sub = q.subquery(Long.class);
                var s = sub.from(SolicitacaoRevisao.class);
                sub.select(s.get("id")).where(cb.equal(s.get("predicao"), r));
                return cb.exists(sub);
            });
        }
        return spec;
    }

    static BigDecimal arredondar(BigDecimal v, int casas) {
        return v == null ? null : v.setScale(casas, RoundingMode.HALF_UP);
    }
}
