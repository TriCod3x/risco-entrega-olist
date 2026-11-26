package br.edu.unifsa.olistrisco.service;

import br.edu.unifsa.olistrisco.dto.Respostas.DashboardResponse;
import br.edu.unifsa.olistrisco.dto.Respostas.DashboardResponse.PontoEvolucao;
import br.edu.unifsa.olistrisco.dto.Respostas.DashboardResponse.PorUsuario;
import br.edu.unifsa.olistrisco.entity.*;
import br.edu.unifsa.olistrisco.repository.PredicaoRepository;
import br.edu.unifsa.olistrisco.repository.SolicitacaoRevisaoRepository;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.stream.Collectors;

/**
 * Dashboard (extra 15) e exportação CSV com mascaramento (extra 16), ambos só para GESTOR.
 * Volume acadêmico: as agregações são feitas em Java sobre as predições do período — mais fácil
 * de ler e de explicar do que SQL específico de banco.
 */
@Service
public class RelatorioService {

    private static final Map<Uf, String> REGIAO = new EnumMap<>(Uf.class);

    static {
        for (Uf u : List.of(Uf.AC, Uf.AP, Uf.AM, Uf.PA, Uf.RO, Uf.RR, Uf.TO)) REGIAO.put(u, "Norte");
        for (Uf u : List.of(Uf.AL, Uf.BA, Uf.CE, Uf.MA, Uf.PB, Uf.PE, Uf.PI, Uf.RN, Uf.SE)) REGIAO.put(u, "Nordeste");
        for (Uf u : List.of(Uf.DF, Uf.GO, Uf.MT, Uf.MS)) REGIAO.put(u, "Centro-Oeste");
        for (Uf u : List.of(Uf.ES, Uf.MG, Uf.RJ, Uf.SP)) REGIAO.put(u, "Sudeste");
        for (Uf u : List.of(Uf.PR, Uf.RS, Uf.SC)) REGIAO.put(u, "Sul");
    }

    private final PredicaoRepository predicoes;
    private final SolicitacaoRevisaoRepository revisoes;
    private final AuditoriaService auditoria;

    public RelatorioService(PredicaoRepository predicoes, SolicitacaoRevisaoRepository revisoes, AuditoriaService auditoria) {
        this.predicoes = predicoes;
        this.revisoes = revisoes;
        this.auditoria = auditoria;
    }

    @Transactional(readOnly = true)
    public DashboardResponse dashboard(LocalDate inicio, LocalDate fim) {
        LocalDate f = fim == null ? LocalDate.now(ZoneOffset.UTC) : fim;
        LocalDate i = inicio == null ? f.minusDays(29) : inicio;
        List<Predicao> lista = doPeriodo(i, f);
        long total = lista.size();

        Map<FaixaRisco, Long> porFaixa = new EnumMap<>(FaixaRisco.class);
        for (FaixaRisco fx : FaixaRisco.values()) porFaixa.put(fx, 0L);
        lista.forEach(p -> porFaixa.merge(p.getFaixaRisco(), 1L, Long::sum));
        Map<FaixaRisco, Double> pct = new EnumMap<>(FaixaRisco.class);
        porFaixa.forEach((k, v) -> pct.put(k, total == 0 ? 0.0 : Math.round(1000.0 * v / total) / 10.0));

        List<PorUsuario> porUsuario = lista.stream()
                .collect(Collectors.groupingBy(p -> p.getUsuario().getId(), LinkedHashMap::new, Collectors.toList()))
                .values().stream()
                .map(ps -> new PorUsuario(ps.get(0).getUsuario().getId(), ps.get(0).getUsuario().getNome(), ps.size(),
                        ps.stream().filter(p -> p.getFaixaRisco() == FaixaRisco.ALTO).count()))
                .sorted(Comparator.comparingLong(PorUsuario::total).reversed()).toList();

        Map<LocalDate, List<Predicao>> porDia = lista.stream()
                .collect(Collectors.groupingBy(p -> p.getCriadoEm().atZone(ZoneOffset.UTC).toLocalDate(), TreeMap::new, Collectors.toList()));
        List<PontoEvolucao> evolucao = new ArrayList<>();
        for (LocalDate d = i; !d.isAfter(f); d = d.plusDays(1)) {
            List<Predicao> ps = porDia.getOrDefault(d, List.of());
            evolucao.add(new PontoEvolucao(d, ps.size(), contar(ps, FaixaRisco.BAIXO), contar(ps, FaixaRisco.MEDIO),
                    contar(ps, FaixaRisco.ALTO)));
        }

        List<SolicitacaoRevisao> abertas = revisoes.findAll().stream().filter(SolicitacaoRevisao::isEmAberto).toList();
        return new DashboardResponse(i, f, total, porFaixa, pct, porUsuario, evolucao, abertas.size(),
                abertas.stream().filter(SolicitacaoRevisao::isAtrasada).count());
    }

    /**
     * CSV para análise fora do sistema, com MASCARAMENTO (DLP, docs/governanca.md §9.1):
     * região em vez de UF, mês/ano em vez de data, faixa de valor em vez de valor, sem IDs de
     * pedido/cliente, sem categoria, e-mail do responsável mascarado. A combinação
     * região + mês/ano + faixa de valor deixou 0,01% de registros únicos no teste de k-anonimato.
     */
    @Transactional(readOnly = true)
    public byte[] exportarCsv(LocalDate inicio, LocalDate fim) {
        LocalDate f = fim == null ? LocalDate.now(ZoneOffset.UTC) : fim;
        LocalDate i = inicio == null ? f.minusDays(89) : inicio;
        List<Predicao> lista = doPeriodo(i, f);
        Set<Long> comRevisao = revisoes.findByPredicaoIdInOrderByCriadoEmDesc(lista.stream().map(Predicao::getId).toList())
                .stream().map(s -> s.getPredicao().getId()).collect(Collectors.toSet());
        DateTimeFormatter mes = DateTimeFormatter.ofPattern("yyyy-MM");
        StringBuilder sb = new StringBuilder("linha;mes_ano_compra;regiao_cliente;regiao_vendedor;faixa_valor;faixa_risco;"
                + "escore;versao_modelo;mes_ano_predicao;responsavel;revisao_solicitada\n");
        int n = 1;
        for (Predicao p : lista) {
            RegistroAnalise r = p.getRegistro();
            sb.append(n++).append(';')
                    .append(r.getDataCompra().format(mes)).append(';')
                    .append(REGIAO.get(r.getUfCliente())).append(';')
                    .append(REGIAO.get(r.getUfVendedor())).append(';')
                    .append(faixaValor(r.getValorProdutos())).append(';')
                    .append(p.getFaixaRisco()).append(';')
                    .append(p.getProbabilidade().setScale(2, RoundingMode.HALF_UP)).append(';')
                    .append(p.getVersaoModelo()).append(';')
                    .append(p.getCriadoEm().atZone(ZoneOffset.UTC).format(mes)).append(';')
                    .append(AuditoriaService.mascararEmail(p.getUsuario().getEmail())).append(';')
                    .append(comRevisao.contains(p.getId()) ? "sim" : "nao").append('\n');
        }
        auditoria.registrar("EXPORTAR_CSV", "predicao", null, true, "periodo=" + i + ".." + f + " linhas=" + lista.size());
        // BOM para o Excel abrir acentos corretamente
        return ("﻿" + sb).getBytes(StandardCharsets.UTF_8);
    }

    /** Mesmas faixas de ml/privacidade.py. */
    static String faixaValor(BigDecimal v) {
        double x = v.doubleValue();
        if (x <= 50) return "ate_50";
        if (x <= 100) return "50_100";
        if (x <= 200) return "100_200";
        if (x <= 500) return "200_500";
        if (x <= 1000) return "500_1000";
        return "acima_1000";
    }

    private List<Predicao> doPeriodo(LocalDate i, LocalDate f) {
        var ini = i.atStartOfDay().toInstant(ZoneOffset.UTC);
        var fimExcl = f.plusDays(1).atStartOfDay().toInstant(ZoneOffset.UTC);
        return predicoes.findAll((r, q, cb) -> cb.and(cb.greaterThanOrEqualTo(r.get("criadoEm"), ini), cb.lessThan(r.get("criadoEm"), fimExcl)),
                Sort.by("criadoEm"));
    }

    private static long contar(List<Predicao> ps, FaixaRisco fx) {
        return ps.stream().filter(p -> p.getFaixaRisco() == fx).count();
    }
}
