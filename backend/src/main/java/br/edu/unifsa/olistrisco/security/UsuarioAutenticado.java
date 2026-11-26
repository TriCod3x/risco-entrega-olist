package br.edu.unifsa.olistrisco.security;

import br.edu.unifsa.olistrisco.entity.Papel;

/**
 * Quem está chamando a API (extraído do JWT válido). É o "principal" do Spring Security;
 * os controllers recebem com @AuthenticationPrincipal.
 */
public record UsuarioAutenticado(Long id, String email, String nome, Papel papel) {

    public boolean isGestor() {
        return papel == Papel.GESTOR;
    }
}
