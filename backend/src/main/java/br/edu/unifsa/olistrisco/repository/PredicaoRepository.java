package br.edu.unifsa.olistrisco.repository;

import br.edu.unifsa.olistrisco.entity.Predicao;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

import java.util.List;

/**
 * Repositório do histórico de predições. Só usamos save() para INSERIR e consultas;
 * não existe método de alteração ou exclusão em nenhum serviço.
 */
public interface PredicaoRepository extends JpaRepository<Predicao, Long>, JpaSpecificationExecutor<Predicao> {

    List<Predicao> findByRegistroIdOrderByCriadoEmDescIdDesc(Long registroId);
}
