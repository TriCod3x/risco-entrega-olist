-- =====================================================================================
-- V2 — Imutabilidade garantida PELO BANCO (só PostgreSQL; os testes em H2 não rodam isto).
-- Mesmo que alguém escreva um UPDATE errado no código, ou acesse o banco por fora,
-- o histórico de predições e o log de auditoria não podem ser alterados nem apagados.
-- =====================================================================================

CREATE OR REPLACE FUNCTION bloquear_alteracao() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'A tabela % é somente inclusão (append-only): % não é permitido', TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_predicao_imutavel
    BEFORE UPDATE OR DELETE ON predicao
    FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao();

CREATE TRIGGER trg_log_auditoria_imutavel
    BEFORE UPDATE OR DELETE ON log_auditoria
    FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao();
