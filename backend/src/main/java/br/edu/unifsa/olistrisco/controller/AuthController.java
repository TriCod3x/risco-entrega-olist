package br.edu.unifsa.olistrisco.controller;

import br.edu.unifsa.olistrisco.dto.ErroResponse;
import br.edu.unifsa.olistrisco.dto.Requisicoes.LoginRequest;
import br.edu.unifsa.olistrisco.dto.Requisicoes.RefreshRequest;
import br.edu.unifsa.olistrisco.dto.Respostas.TokenResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.UsuarioResponse;
import br.edu.unifsa.olistrisco.security.UsuarioAutenticado;
import br.edu.unifsa.olistrisco.service.AuthService;
import br.edu.unifsa.olistrisco.service.UsuarioService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.security.SecurityRequirements;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
@Tag(name = "1. Autenticação", description = "Login com e-mail e senha (JWT + BCrypt) e renovação do token")
public class AuthController {

    private final AuthService auth;
    private final UsuarioService usuarios;

    public AuthController(AuthService auth, UsuarioService usuarios) {
        this.auth = auth;
        this.usuarios = usuarios;
    }

    @PostMapping("/login")
    @SecurityRequirements  // público: sem cadeado
    @Operation(summary = "Login", description = "Devolve o accessToken (JWT, 30 min) e o refreshToken (7 dias).")
    @ApiResponse(responseCode = "200", description = "Autenticado")
    @ApiResponse(responseCode = "400", description = "E-mail/senha ausentes", content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    @ApiResponse(responseCode = "401", description = "E-mail ou senha inválidos", content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    @ApiResponse(responseCode = "429", description = "Muitas tentativas (rate limit por IP)", content = @Content(schema = @Schema(implementation = ErroResponse.class)))
    public TokenResponse login(@Valid @RequestBody LoginRequest req) {
        return auth.login(req);
    }

    @PostMapping("/refresh")
    @SecurityRequirements
    @Operation(summary = "Renovar o token", description = "Troca o refreshToken por um par novo; o antigo deixa de valer (rotação).")
    @ApiResponse(responseCode = "200", description = "Novo par de tokens")
    @ApiResponse(responseCode = "401", description = "Refresh token inválido, expirado ou já usado")
    public TokenResponse refresh(@Valid @RequestBody RefreshRequest req) {
        return auth.renovar(req.refreshToken());
    }

    @PostMapping("/logout")
    @Operation(summary = "Logout", description = "Revoga o refreshToken informado.")
    @ApiResponse(responseCode = "204", description = "Revogado")
    public ResponseEntity<Void> logout(@Valid @RequestBody RefreshRequest req) {
        auth.logout(req.refreshToken());
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/me")
    @Operation(summary = "Quem sou eu", description = "Dados do usuário dono do token.")
    @ApiResponse(responseCode = "200", description = "Usuário autenticado")
    @ApiResponse(responseCode = "401", description = "Sem token válido")
    public UsuarioResponse me(@AuthenticationPrincipal UsuarioAutenticado u) {
        return usuarios.buscar(u.id());
    }
}
