package br.edu.unifsa.olistrisco.controller;

import br.edu.unifsa.olistrisco.dto.Requisicoes.UsuarioAtualizarRequest;
import br.edu.unifsa.olistrisco.dto.Requisicoes.UsuarioCriarRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.*;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import br.edu.unifsa.olistrisco.service.AuditoriaService;
import br.edu.unifsa.olistrisco.service.PredicaoService;
import br.edu.unifsa.olistrisco.service.RelatorioService;
import br.edu.unifsa.olistrisco.service.UsuarioService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springdoc.core.annotations.ParameterObject;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;

/**
 * Tudo que é exclusivo do GESTOR: auditoria, dashboard, exportação e gestão de usuários.
 * Proteção dupla: a SecurityConfig já exige ROLE_GESTOR nessas URLs, e o @PreAuthorize da classe
 * repete a regra (se alguém mudar a URL por engano, a proteção continua).
 */
@RestController
@RequestMapping("/api")
@PreAuthorize("hasRole('GESTOR')")
@Tag(name = "5. Gestão (só GESTOR)", description = "Auditoria, dashboard, exportação mascarada e usuários. OPERADOR recebe 403.")
public class GestaoController {

    private final AuditoriaService auditoria;
    private final RelatorioService relatorios;
    private final UsuarioService usuarios;
    private final PredicaoService predicoes;

    public GestaoController(AuditoriaService auditoria, RelatorioService relatorios, UsuarioService usuarios,
                            PredicaoService predicoes) {
        this.auditoria = auditoria;
        this.relatorios = relatorios;
        this.usuarios = usuarios;
        this.predicoes = predicoes;
    }

    // ----------------------------------------------------------------------- auditoria e relatórios
    @GetMapping("/auditoria")
    @Operation(summary = "Log de auditoria (quem fez o quê, quando, de onde)")
    @ApiResponse(responseCode = "200", description = "Página do log")
    public Pagina<AuditoriaResponse> auditoria(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate inicio,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate fim,
            @RequestParam(required = false) Long usuarioId,
            @RequestParam(required = false) String acao,
            @ParameterObject @PageableDefault(size = 50, sort = "criadoEm", direction = Sort.Direction.DESC) Pageable pageable) {
        return auditoria.listar(inicio, fim, usuarioId, acao, pageable);
    }

    @GetMapping("/dashboard")
    @Operation(summary = "Indicadores", description = "Total, por faixa, %, por usuário, evolução diária e revisões em aberto. Padrão: últimos 30 dias.")
    public DashboardResponse dashboard(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate inicio,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate fim) {
        return relatorios.dashboard(inicio, fim);
    }

    @GetMapping(value = "/exportacao/predicoes.csv", produces = "text/csv")
    @Operation(summary = "Exportar predições em CSV com mascaramento",
            description = "Região (não UF), mês/ano (não data), faixa de valor (não valor), sem IDs de pedido/cliente, e-mail mascarado.")
    public ResponseEntity<byte[]> exportar(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate inicio,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate fim) {
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"predicoes_mascarado.csv\"")
                .contentType(MediaType.parseMediaType("text/csv; charset=UTF-8"))
                .body(relatorios.exportarCsv(inicio, fim));
    }

    // ----------------------------------------------------------------------- usuários
    @GetMapping("/usuarios")
    @Operation(summary = "Listar usuários")
    public Pagina<UsuarioResponse> listarUsuarios(@ParameterObject @PageableDefault(size = 20, sort = "nome") Pageable pageable) {
        return usuarios.listar(pageable);
    }

    @GetMapping("/usuarios/{id}")
    @Operation(summary = "Buscar usuário")
    public UsuarioResponse buscarUsuario(@PathVariable Long id) {
        return usuarios.buscar(id);
    }

    @PostMapping("/usuarios")
    @Operation(summary = "Criar usuário")
    @ApiResponse(responseCode = "201", description = "Criado")
    @ApiResponse(responseCode = "409", description = "E-mail já cadastrado")
    public ResponseEntity<UsuarioResponse> criarUsuario(@Valid @RequestBody UsuarioCriarRequest req) {
        return ResponseEntity.status(201).body(usuarios.criar(req));
    }

    @PutMapping("/usuarios/{id}")
    @Operation(summary = "Alterar usuário (nome, papel, ativo e, opcionalmente, senha)")
    @ApiResponse(responseCode = "200", description = "Alterado")
    @ApiResponse(responseCode = "422", description = "Tentativa de desativar/rebaixar a si mesmo")
    public UsuarioResponse atualizarUsuario(@PathVariable Long id, @Valid @RequestBody UsuarioAtualizarRequest req,
                                            @AuthenticationPrincipal UsuarioAutenticado u) {
        return usuarios.atualizar(id, req, u);
    }

    @DeleteMapping("/usuarios/{id}")
    @Operation(summary = "Desativar usuário", description = "Não apaga: desativa e revoga os tokens (o histórico continua íntegro).")
    @ApiResponse(responseCode = "204", description = "Desativado")
    public ResponseEntity<Void> desativarUsuario(@PathVariable Long id, @AuthenticationPrincipal UsuarioAutenticado u) {
        usuarios.desativar(id, u);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/usuarios/{id}/predicoes")
    @Operation(summary = "Predições executadas por um usuário")
    public Pagina<PredicaoResponse> predicoesDoUsuario(@PathVariable Long id,
                                                       @ParameterObject @PageableDefault(size = 20, sort = "criadoEm", direction = Sort.Direction.DESC) Pageable pageable) {
        return predicoes.doUsuario(id, pageable);
    }
}
