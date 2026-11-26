package br.edu.unifsa.olistrisco.repository;

import br.edu.unifsa.olistrisco.entity.RegistroAnalise;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

import java.util.Optional;

public interface RegistroAnaliseRepository extends JpaRepository<RegistroAnalise, Long>,
        JpaSpecificationExecutor<RegistroAnalise> {

    /** Busca só registros não excluídos (soft delete). */
    Optional<RegistroAnalise> findByIdAndExcluidoEmIsNull(Long id);
}
