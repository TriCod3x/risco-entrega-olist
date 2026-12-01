package br.edu.unifsa.olistrisco.controller;

import br.edu.unifsa.olistrisco.dto.ErroResponse;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RevisaoRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.PredicaoResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.RevisaoResponse;
import br.edu.unifsa.olistrisco.entity.FaixaRisco;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import br.edu.unifsa.olistrisco.service.PredicaoService;
import br.edu.unifsa.olistrisco.service.RevisaoService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springdoc.core.annotations.ParameterObject;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;

@RestController
@RequestMapping("/api/predicoes")
@Tag(name = "3. Predições", description = "Histórico IMUTÁVEL de predições (não há PUT/DELETE) e pedido de revisão humana")
public class PredicaoController {

    private final PredicaoService predicoes;
    private final RevisaoService revisoes;

    public PredicaoController(PredicaoService predicoes, RevisaoService revisoes) {
        this.predicoes = predicoes;
        this.revisoes = revisoes;
    }

    @GetMapping
    @Operation(summary = "Histórico de predições (paginado, com filtros)",
            description = "GESTOR: histórico geral (auditoria). OPERADOR: só as predições dos próprios registros.")
    public Pagina<PredicaoResponse> listar(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate inicio,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate fim,
            @Parameter(description = "Só GESTOR: quem executou") @RequestParam(required = false) Long usuarioId,
            @RequestParam(required = false) FaixaRisco faixa,
            @Parameter(description = "true = só as que têm pedido de revisão") @RequestParam(required = false) Boolean comRevisao,
            @ParameterObject @PageableDefault(size = 20, sort = "criadoEm", direction = Sort.Direction.DESC) Pageable pageable,
            @AuthenticationPrincipal UsuarioAutenticado u) {
        return predicoes.listar(u, inicio, fim, usuarioId, faixa, comRevisao, pageable);
    }

    @GetMapping("/{id}")
    @Operation(summary = "Buscar predição por id")
    @ApiResponse(responseCode = "200", description = "Encontrada")
    @ApiResponse(responseCode = "404", description = "Não existe ou não é visível para este usuário",
            content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    public PredicaoResponse buscar(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        return predicoes.buscar(id, u);
    }

    @PostMapping("/{id}/revisoes")
    @Operation(summary = "Solicitar revisão humana (LGPD art. 20)",
            description = "Registra o pedido de revisão; um GESTOR diferente analisa em até 15 dias. A predição não é alterada.")
    @ApiResponse(responseCode = "201", description = "Solicitação registrada")
    @ApiResponse(responseCode = "400", description = "Motivo ausente ou curto demais")
    @ApiResponse(responseCode = "404", description = "Predição inexistente ou não visível")
    @ApiResponse(responseCode = "409", description = "Já existe revisão em aberto para esta predição",
            content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    public ResponseEntity<RevisaoResponse> solicitarRevisao(@PathVariable Long id, @Valid @RequestBody RevisaoRequest req,
                                                            @AuthenticationPrincipal UsuarioAutenticado u) {
        return ResponseEntity.status(201).body(revisoes.solicitar(id, req, u));
    }
}
