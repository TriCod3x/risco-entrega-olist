package br.edu.unifsa.olistrisco.controller;

import br.edu.unifsa.olistrisco.dto.ErroResponse;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RevisaoDecisaoRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.RevisaoResponse;
import br.edu.unifsa.olistrisco.entity.StatusRevisao;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import br.edu.unifsa.olistrisco.service.RevisaoService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springdoc.core.annotations.ParameterObject;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/revisoes")
@Tag(name = "4. Revisões humanas", description = "Acompanhamento e decisão das revisões (LGPD art. 20)")
public class RevisaoController {

    private final RevisaoService service;

    public RevisaoController(RevisaoService service) {
        this.service = service;
    }

    @GetMapping
    @Operation(summary = "Listar revisões", description = "GESTOR: todas. OPERADOR: as que ele pediu.")
    public Pagina<RevisaoResponse> listar(@RequestParam(required = false) StatusRevisao status,
                                          @ParameterObject @PageableDefault(size = 20, sort = "criadoEm", direction = Sort.Direction.DESC) Pageable pageable,
                                          @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.listar(u, status, pageable);
    }

    @GetMapping("/{id}")
    @Operation(summary = "Buscar revisão")
    public RevisaoResponse buscar(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.buscar(id, u);
    }

    @PatchMapping("/{id}")
    @PreAuthorize("hasRole('GESTOR')")
    @Operation(summary = "Andamento/decisão da revisão (só GESTOR)",
            description = "EM_ANALISE marca o início; CONCLUIDA exige decisão (MANTIDA/ALTERADA) e justificativa.")
    @ApiResponse(responseCode = "200", description = "Atualizada")
    @ApiResponse(responseCode = "403", description = "Operador não decide revisões", content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    @ApiResponse(responseCode = "409", description = "Revisão já concluída")
    @ApiResponse(responseCode = "422", description = "Revisor é o próprio solicitante ou quem fez a análise")
    public RevisaoResponse decidir(@PathVariable Long id, @Valid @RequestBody RevisaoDecisaoRequest req,
                                   @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.decidir(id, req, u);
    }
}
