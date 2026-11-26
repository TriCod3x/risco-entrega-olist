package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.dto.AnaliseRequest;
import br.edu.unifsa.olistrisco.dto.ErroResponse.CampoErro;
import br.edu.unifsa.olistrisco.dto.Respostas.AnaliseResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.PredicaoResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.UsuarioResumo;
import br.edu.unifsa.olistrisco.entity.Predicao;
import br.edu.unifsa.olistrisco.entity.RegistroAnalise;
import br.edu.unifsa.olistrisco.entity.Usuario;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.mapper.Mapeador;
import br.edu.unifsa.olistrisco.repository.RegistroAnaliseRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

/**
 * CRUD dos registros de análise. Regras principais:
 *  - criar/atualizar = salvar os dados do pedido + executar o modelo (nova linha no histórico);
 *  - o OPERADOR só enxerga os próprios registros; pedir o de outro dá 404 (não revelamos que existe);
 *  - excluir é lógico (soft delete): o histórico de predições é preservado para auditoria.
 */
@Service
public class AnaliseService {

    private final RegistroAnaliseRepository repo;
    private final UsuarioRepository usuarios;
    private final PredicaoService predicoes;
    private final ModeloClient modelo;
    private final AuditoriaService auditoria;

    public AnaliseService(RegistroAnaliseRepository repo, UsuarioRepository usuarios, PredicaoService predicoes,
                          ModeloClient modelo, AuditoriaService auditoria) {
        this.repo = repo;
        this.usuarios = usuarios;
        this.predicoes = predicoes;
        this.modelo = modelo;
        this.auditoria = auditoria;
    }

    @Transactional
    public AnaliseResponse criar(AnaliseRequest req, UsuarioAutenticado atual) {
        validarCategoria(req.categoriaPrincipal());
        Usuario responsavel = usuarios.getReferenceById(atual.id());
        RegistroAnalise r = new RegistroAnalise();
        r.setResponsavel(responsavel);
        Mapeador.preencher(r, req);
        r = repo.save(r);
        Predicao p = predicoes.executar(r, responsavel);  // se o modelo falhar, a transação inteira volta (nada é salvo)
        auditoria.registrar("CRIAR_ANALISE", "registro_analise", r.getId(), true, null);
        return Mapeador.analise(r, Mapeador.predicao(p, null), null);
    }

    @Transactional(readOnly = true)
    public Pagina<AnaliseResponse> listar(UsuarioAutenticado atual, LocalDate inicio, LocalDate fim, Long usuarioId,
                                          String codigoPedido, Pageable pageable) {
        Specification<RegistroAnalise> spec = (r, q, cb) -> cb.isNull(r.get("excluidoEm"));
        if (!atual.isGestor()) {
            spec = spec.and((r, q, cb) -> cb.equal(r.get("responsavel").get("id"), atual.id()));
        } else if (usuarioId != null) {
            spec = spec.and((r, q, cb) -> cb.equal(r.get("responsavel").get("id"), usuarioId));
        }
        if (inicio != null) {
            spec = spec.and((r, q, cb) -> cb.greaterThanOrEqualTo(r.get("criadoEm"), inicio.atStartOfDay().toInstant(ZoneOffset.UTC)));
        }
        if (fim != null) {
            spec = spec.and((r, q, cb) -> cb.lessThan(r.get("criadoEm"), fim.plusDays(1).atStartOfDay().toInstant(ZoneOffset.UTC)));
        }
        if (codigoPedido != null && !codigoPedido.isBlank()) {
            spec = spec.and((r, q, cb) -> cb.equal(r.get("codigoPedido"), codigoPedido.trim()));
        }
        return Pagina.de(repo.findAll(spec, pageable).map(r -> {
            List<PredicaoResponse> hist = predicoes.doRegistro(r.getId());
            return Mapeador.analise(r, hist.isEmpty() ? null : hist.get(0), null);
        }));
    }

    @Transactional(readOnly = true)
    public AnaliseResponse buscar(Long id, UsuarioAutenticado atual) {
        RegistroAnalise r = carregarVisivel(id, atual);
        List<PredicaoResponse> hist = predicoes.doRegistro(r.getId());
        return Mapeador.analise(r, hist.isEmpty() ? null : hist.get(0), hist);
    }

    /** Atualiza os dados do pedido e executa o modelo de novo. As predições antigas ficam intactas
     *  (cada uma guarda a entrada exata com que foi feita). */
    @Transactional
    public AnaliseResponse atualizar(Long id, AnaliseRequest req, UsuarioAutenticado atual) {
        RegistroAnalise r = carregarVisivel(id, atual);
        validarCategoria(req.categoriaPrincipal());
        Mapeador.preencher(r, req);
        repo.saveAndFlush(r);
        predicoes.executar(r, usuarios.getReferenceById(atual.id()));
        auditoria.registrar("ATUALIZAR_ANALISE", "registro_analise", r.getId(), true, null);
        List<PredicaoResponse> hist = predicoes.doRegistro(r.getId());
        return Mapeador.analise(r, hist.get(0), hist);
    }

    /** Executa o modelo novamente sobre os mesmos dados (ex.: depois de um modelo novo). */
    @Transactional
    public PredicaoResponse reexecutar(Long id, UsuarioAutenticado atual) {
        RegistroAnalise r = carregarVisivel(id, atual);
        Predicao p = predicoes.executar(r, usuarios.getReferenceById(atual.id()));
        return Mapeador.predicao(p, null);
    }

    @Transactional
    public void excluir(Long id, UsuarioAutenticado atual) {
        RegistroAnalise r = carregarVisivel(id, atual);
        r.setExcluidoEm(Instant.now());
        auditoria.registrar("EXCLUIR_ANALISE", "registro_analise", r.getId(), true, "soft delete");
    }

    @Transactional(readOnly = true)
    public List<PredicaoResponse> historico(Long id, UsuarioAutenticado atual) {
        return predicoes.doRegistro(carregarVisivel(id, atual).getId());
    }

    @Transactional(readOnly = true)
    public UsuarioResumo responsavel(Long id, UsuarioAutenticado atual) {
        return Mapeador.resumo(carregarVisivel(id, atual).getResponsavel());
    }

    RegistroAnalise carregarVisivel(Long id, UsuarioAutenticado atual) {
        RegistroAnalise r = repo.findByIdAndExcluidoEmIsNull(id)
                .orElseThrow(() -> new ApiException.RecursoNaoEncontrado("Registro de análise", id));
        if (!atual.isGestor() && !r.getResponsavel().getId().equals(atual.id())) {
            throw new ApiException.RecursoNaoEncontrado("Registro de análise", id);
        }
        return r;
    }

    /** ACU-09: a categoria precisa existir no catálogo do modelo (lista do input_schema, em cache). */
    @SuppressWarnings("unchecked")
    void validarCategoria(String categoria) {
        Map<String, Object> campos = (Map<String, Object>) modelo.schema().get("campos");
        Map<String, Object> cat = (Map<String, Object>) campos.get("categoria_principal");
        List<String> validas = (List<String>) cat.get("valores");
        if (!validas.contains(categoria.trim())) {
            throw new ApiException.RegraNegocio("Categoria fora do catálogo do modelo",
                    List.of(new CampoErro("categoriaPrincipal", "categoria '" + categoria + "' não existe no catálogo (ACU-09)")));
        }
    }
}
