package br.edu.unifsa.olistrisco.config;

import br.edu.unifsa.olistrisco.security.JwtAuthFilter;
import br.edu.unifsa.olistrisco.security.RateLimitFilter;
import br.edu.unifsa.olistrisco.security.RespostasSeguranca;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

import java.util.Arrays;
import java.util.List;

/**
 * Regras de acesso. Duas camadas, como pede o requisito:
 *  1. SecurityFilterChain (aqui): o que é público, o que exige login e o que é só de GESTOR por URL;
 *  2. @PreAuthorize nos controllers + filtro por dono nos serviços: o OPERADOR só enxerga os
 *     próprios registros e predições (consulta de registro alheio -> 404).
 */
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    /**
     * BCrypt: hash LENTO e com salt aleatório por senha (embutido no próprio hash).
     * Lento de propósito (custo 10 = 2^10 rodadas): testar milhões de senhas num vazamento fica caro.
     * O salt faz duas senhas iguais gerarem hashes diferentes (inutiliza tabelas pré-computadas).
     */
    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder(10);
    }

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http, JwtAuthFilter jwtFilter, RateLimitFilter rateLimit,
                                           RespostasSeguranca respostas) throws Exception {
        http
                // API stateless com token no cabeçalho (não usa cookie de sessão) -> CSRF não se aplica
                .csrf(c -> c.disable())
                .cors(Customizer.withDefaults())   // usa o bean corsConfigurationSource abaixo
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .headers(h -> h.frameOptions(f -> f.deny()))
                .exceptionHandling(e -> e.authenticationEntryPoint(respostas).accessDeniedHandler(respostas))
                .authorizeHttpRequests(a -> a
                        .requestMatchers(HttpMethod.POST, "/api/auth/login", "/api/auth/refresh").permitAll()
                        .requestMatchers("/api/publico/**").permitAll()
                        .requestMatchers("/swagger-ui.html", "/swagger-ui/**", "/v3/api-docs/**").permitAll()
                        .requestMatchers("/actuator/health/**", "/actuator/health").permitAll()
                        .requestMatchers("/api/auditoria/**", "/api/dashboard/**", "/api/exportacao/**", "/api/usuarios/**")
                        .hasRole("GESTOR")
                        .anyRequest().authenticated())
                .addFilterBefore(jwtFilter, UsernamePasswordAuthenticationFilter.class)
                .addFilterAfter(rateLimit, JwtAuthFilter.class);
        return http.build();
    }

    /** Os filtros são @Component; sem isto o Spring Boot os registraria DE NOVO fora da cadeia de segurança. */
    @Bean
    public FilterRegistrationBean<JwtAuthFilter> naoRegistrarJwtFora(JwtAuthFilter f) {
        var r = new FilterRegistrationBean<>(f);
        r.setEnabled(false);
        return r;
    }

    @Bean
    public FilterRegistrationBean<RateLimitFilter> naoRegistrarRateLimitFora(RateLimitFilter f) {
        var r = new FilterRegistrationBean<>(f);
        r.setEnabled(false);
        return r;
    }

    /** CORS: só as origens do front-end configuradas em CORS_ORIGENS podem chamar a API pelo navegador. */
    @Bean
    public CorsConfigurationSource corsConfigurationSource(AppProperties props) {
        var c = new CorsConfiguration();
        c.setAllowedOrigins(Arrays.stream(props.cors().origens().split(",")).map(String::trim).toList());
        c.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
        c.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        c.setExposedHeaders(List.of("Content-Disposition"));
        c.setMaxAge(3600L);
        var src = new UrlBasedCorsConfigurationSource();
        src.registerCorsConfiguration("/api/**", c);
        return src;
    }
}
