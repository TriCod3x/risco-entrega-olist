package br.edu.unifsa.olistrisco.controller;

import br.edu.unifsa.olistrisco.dto.AnaliseRequest;
import br.edu.unifsa.olistrisco.dto.ErroResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.AnaliseResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.Pagina;
import br.edu.unifsa.olistrisco.dto.Respostas.PredicaoResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.UsuarioResumo;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import br.edu.unifsa.olistrisco.service.AnaliseService;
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
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

import java.time.LocalDate;
import java.util.List;

@RestController
@RequestMapping("/api/analises")
@Tag(name = "2. Análises", description = "CRUD dos registros de análise (dados do pedido). Criar/atualizar executa o modelo. "
        + "OPERADOR vê só os próprios registros; GESTOR vê todos.")
public class AnaliseController {

    private final AnaliseService service;

    public AnaliseController(AnaliseService service) {
        this.service = service;
    }

    @PostMapping
    @Operation(summary = "Criar análise e executar o modelo",
            description = "Valida o pedido (mesmas regras de qualidade da governança), salva o registro e grava a "
                    + "primeira predição no histórico.")
    @ApiResponse(responseCode = "201", description = "Criado; header Location aponta para o registro")
    @ApiResponse(responseCode = "400", description = "Campo obrigatório ausente, tipo errado ou regra violada (ACU/CON/TEM)",
            content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    @ApiResponse(responseCode = "401", description = "Sem token", content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    @ApiResponse(responseCode = "422", description = "Categoria fora do catálogo do modelo (ACU-09)",
            content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    @ApiResponse(responseCode = "503", description = "Serviço do modelo indisponível (nada é salvo)",
            content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    public ResponseEntity<AnaliseResponse> criar(@Valid @RequestBody AnaliseRequest req,
                                                 @AuthenticationPrincipal UsuarioAutenticado u) {
        AnaliseResponse criado = service.criar(req, u);
        var local = ServletUriComponentsBuilder.fromCurrentRequest().path("/{id}").buildAndExpand(criado.id()).toUri();
        return ResponseEntity.created(local).body(criado);
    }

    @GetMapping
    @Operation(summary = "Listar análises (paginado, com filtros)",
            description = "OPERADOR: só as próprias (o filtro usuarioId é ignorado). GESTOR: todas, podendo filtrar por usuário.")
    public Pagina<AnaliseResponse> listar(
            @Parameter(description = "Criadas a partir de (AAAA-MM-DD)") @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate inicio,
            @Parameter(description = "Criadas até (AAAA-MM-DD)") @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate fim,
            @Parameter(description = "Só GESTOR: id do responsável") @RequestParam(required = false) Long usuarioId,
            @RequestParam(required = false) String codigoPedido,
            @ParameterObject @PageableDefault(size = 20, sort = "criadoEm", direction = Sort.Direction.DESC) Pageable pageable,
            @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.listar(u, inicio, fim, usuarioId, codigoPedido, pageable);
    }

    @GetMapping("/{id}")
    @Operation(summary = "Buscar análise por id (com histórico de predições)")
    @ApiResponse(responseCode = "200", description = "Encontrado")
    @ApiResponse(responseCode = "404", description = "Não existe, foi excluído, ou pertence a outro operador",
            content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    public AnaliseResponse buscar(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.buscar(id, u);
    }

    @PutMapping("/{id}")
    @Operation(summary = "Atualizar os dados do pedido",
            description = "Grava os novos dados e executa o modelo de novo (nova linha no histórico). As predições "
                    + "anteriores não mudam: cada uma guarda a entrada exata com que foi feita.")
    @ApiResponse(responseCode = "200", description = "Atualizado")
    @ApiResponse(responseCode = "400", description = "Dados inválidos")
    @ApiResponse(responseCode = "404", description = "Não encontrado")
    @ApiResponse(responseCode = "422", description = "Categoria fora do catálogo")
    public AnaliseResponse atualizar(@PathVariable Long id, @Valid @RequestBody AnaliseRequest req,
                                     @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.atualizar(id, req, u);
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "Excluir análise (exclusão lógica)",
            description = "Soft delete: some das listagens, mas o histórico de predições continua guardado para auditoria.")
    @ApiResponse(responseCode = "204", description = "Excluído")
    @ApiResponse(responseCode = "404", description = "Não encontrado")
    public ResponseEntity<Void> excluir(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        service.excluir(id, u);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/{id}/predicoes")
    @Operation(summary = "Histórico de predições do registro (mais recente primeiro)")
    public List<PredicaoResponse> historico(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.historico(id, u);
    }

    @PostMapping("/{id}/predicoes")
    @Operation(summary = "Executar o modelo de novo sobre os mesmos dados", description = "Útil depois de uma nova versão do modelo.")
    @ApiResponse(responseCode = "201", description = "Nova predição gravada")
    @ApiResponse(responseCode = "503", description = "Modelo indisponível")
    public ResponseEntity<PredicaoResponse> reexecutar(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        return ResponseEntity.status(201).body(service.reexecutar(id, u));
    }

    @GetMapping("/{id}/responsavel")
    @Operation(summary = "Usuário responsável pela análise")
    public UsuarioResumo responsavel(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        return service.responsavel(id, u);
    }
}
