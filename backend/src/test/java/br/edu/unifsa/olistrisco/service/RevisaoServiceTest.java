package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.config.AppProperties;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RevisaoDecisaoRequest;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RevisaoRequest;
import br.edu.unifsa.olistrisco.entity.*;
import br.edu.unifsa.olistrisco.exception.ApiException;
import br.edu.unifsa.olistrisco.repository.SolicitacaoRevisaoRepository;
import br.edu.unifsa.olistrisco.repository.UsuarioRepository;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Instant;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

/** Teste unitário com Mockito: regras do serviço de revisão sem banco nem Spring. */
@ExtendWith(MockitoExtension.class)
class RevisaoServiceTest {

    @Mock SolicitacaoRevisaoRepository repo;
    @Mock PredicaoService predicoes;
    @Mock UsuarioRepository usuarios;
    @Mock AuditoriaService auditoria;
    RevisaoService service;

    final UsuarioAutenticado gestor = new UsuarioAutenticado(10L, "g@x", "Gestor", Papel.GESTOR);
    final UsuarioAutenticado operador = new UsuarioAutenticado(20L, "o@x", "Operador", Papel.OPERADOR);

    @BeforeEach
    void criar() {
        var props = new AppProperties(null, null, null, new AppProperties.Revisao(15), null, null);
        service = new RevisaoService(repo, predicoes, usuarios, auditoria, props);
    }

    private SolicitacaoRevisao revisaoPedidaPor(long solicitanteId) {
        Usuario u = new Usuario("Quem pediu", "q@x", "hash", Papel.GESTOR);
        ReflectionTestUtils.setField(u, "id", solicitanteId);
        return new SolicitacaoRevisao(mock(Predicao.class), u, "motivo qualquer", Instant.now().plusSeconds(60));
    }

    @Test
    void naoPermiteDuasRevisoesEmAberto() {
        Predicao p = mock(Predicao.class);
        when(p.getId()).thenReturn(1L);
        when(predicoes.carregarVisivel(1L, operador)).thenReturn(p);
        when(repo.existsByPredicaoIdAndStatusIn(eq(1L), anyCollection())).thenReturn(true);
        assertThatThrownBy(() -> service.solicitar(1L, new RevisaoRequest("motivo suficiente"), operador))
                .isInstanceOf(ApiException.Conflito.class);
        verify(repo, never()).save(any());
    }

    @Test
    void revisorNaoPodeSerOSolicitante() {
        when(repo.findById(5L)).thenReturn(Optional.of(revisaoPedidaPor(gestor.id())));
        assertThatThrownBy(() -> service.decidir(5L, new RevisaoDecisaoRequest(StatusRevisao.EM_ANALISE, null, null, null), gestor))
                .isInstanceOf(ApiException.RegraNegocio.class);
    }

    @Test
    void revisorNaoPodeSerQuemFezAAnalise() {
        Usuario autor = new Usuario("Gestor", "g@x", "hash", Papel.GESTOR);
        ReflectionTestUtils.setField(autor, "id", gestor.id());
        SolicitacaoRevisao s = revisaoPedidaPor(99L);
        Predicao p = s.getPredicao();
        when(p.getUsuario()).thenReturn(autor);
        when(repo.findById(5L)).thenReturn(Optional.of(s));
        assertThatThrownBy(() -> service.decidir(5L, new RevisaoDecisaoRequest(StatusRevisao.EM_ANALISE, null, null, null), gestor))
                .isInstanceOf(ApiException.RegraNegocio.class).hasMessageContaining("quem fez a análise");
    }

    @Test
    void revisaoConcluidaNaoPodeMudar() {
        SolicitacaoRevisao s = revisaoPedidaPor(99L);
        s.setStatus(StatusRevisao.CONCLUIDA);
        when(repo.findById(5L)).thenReturn(Optional.of(s));
        assertThatThrownBy(() -> service.decidir(5L, new RevisaoDecisaoRequest(StatusRevisao.EM_ANALISE, null, null, null), gestor))
                .isInstanceOf(ApiException.Conflito.class);
    }
}
