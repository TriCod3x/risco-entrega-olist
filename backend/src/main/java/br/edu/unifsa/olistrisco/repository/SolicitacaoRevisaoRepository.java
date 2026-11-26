package br.edu.unifsa.olistrisco.repository;

import br.edu.unifsa.olistrisco.entity.SolicitacaoRevisao;
import br.edu.unifsa.olistrisco.entity.StatusRevisao;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Collection;
import java.util.List;

public interface SolicitacaoRevisaoRepository extends JpaRepository<SolicitacaoRevisao, Long> {

    boolean existsByPredicaoIdAndStatusIn(Long predicaoId, Collection<StatusRevisao> status);

    List<SolicitacaoRevisao> findByPredicaoIdInOrderByCriadoEmDesc(Collection<Long> predicaoIds);

    Page<SolicitacaoRevisao> findBySolicitanteId(Long solicitanteId, Pageable pageable);

    Page<SolicitacaoRevisao> findByStatus(StatusRevisao status, Pageable pageable);

    Page<SolicitacaoRevisao> findBySolicitanteIdAndStatus(Long solicitanteId, StatusRevisao status, Pageable pageable);

    long countByStatusIn(Collection<StatusRevisao> status);
}
