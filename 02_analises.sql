-- =============================================================================
-- MERIDIAN COMPONENTS | SUPPLY CHAIN ANALYSIS
-- Script: 02_analises.sql
-- Objetivo: Análise de desempenho operacional, fornecedores, rentabilidade
-- e gestão de estoques.
-- Ferramenta: DuckDB
-- =============================================================================

CREATE OR REPLACE VIEW product  AS SELECT * FROM read_csv_auto('dados_originais/product.csv');
CREATE OR REPLACE VIEW supplier AS SELECT * FROM read_csv_auto('dados_originais/supplier.csv');
CREATE OR REPLACE VIEW carrier  AS SELECT * FROM read_csv_auto('dados_originais/carrier.csv');
CREATE OR REPLACE VIEW purchase_order      AS SELECT * FROM read_csv_auto('dados_originais/purchase_order.csv');
CREATE OR REPLACE VIEW purchase_order_line AS SELECT * FROM read_csv_auto('dados_originais/purchase_order_line.csv');
CREATE OR REPLACE VIEW shipment      AS SELECT * FROM read_csv_auto('dados_originais/shipment.csv');
CREATE OR REPLACE VIEW shipment_line AS SELECT * FROM read_csv_auto('dados_originais/shipment_line.csv');
CREATE OR REPLACE VIEW inventory_snapshot AS SELECT * FROM read_csv_auto('dados_originais/inventory_snapshot.csv');

-- -----------------------------------------------------------------------------
-- Q0. Integridade: itens de remessa sem cabeçalho (esperado: 0)
-- -----------------------------------------------------------------------------
SELECT COUNT(*) AS itens_orfaos
FROM shipment_line sl LEFT JOIN shipment s USING (shipment_id)
WHERE s.shipment_id IS NULL;

-- -----------------------------------------------------------------------------
-- Q1. FORNECEDORES: atraso por fornecedor  (granularidade: 1 linha por PO ENTREGUE)
--     Atraso = entrega real - data prometida. POs cancelados ficam de fora.
-- -----------------------------------------------------------------------------
WITH po_entregue AS (
    SELECT po_id, supplier_id,
           date_diff('day', promised_date, actual_delivery_date) AS dias_atraso
    FROM purchase_order
    WHERE status = 'Delivered'
)
SELECT s.supplier_name, s.tier, s.country, s.quality_rating, s.is_single_source,
       COUNT(*)                                        AS pos_entregues,
       ROUND(AVG((dias_atraso > 0)::INT) * 100, 1)     AS pct_atrasados,
       ROUND(AVG(dias_atraso), 2)                      AS atraso_medio_dias,
       MAX(dias_atraso)                                AS atraso_max_dias
FROM po_entregue p JOIN supplier s USING (supplier_id)
GROUP BY ALL
ORDER BY pct_atrasados DESC, atraso_medio_dias DESC;

-- -----------------------------------------------------------------------------
-- Q2. FORNECEDORES: taxa de rejeição por nível (tier)  (granularidade: ITEM de PO)
--     Taxa de rejeição = rejeitado / recebido. Só POs entregues.
-- -----------------------------------------------------------------------------
SELECT s.tier,
       COUNT(DISTINCT s.supplier_id)                              AS fornecedores,
       ROUND(AVG(s.quality_rating), 2)                            AS nota_media_cadastro,
       ROUND(SUM(l.qty_rejected) * 100.0 / SUM(l.qty_received), 2) AS taxa_rejeicao_pct,
       ROUND(SUM(l.qty_received * l.unit_cost) / 1e6, 1)          AS gasto_milhoes
FROM purchase_order_line l
JOIN purchase_order po USING (po_id)
JOIN supplier s USING (supplier_id)
WHERE po.status = 'Delivered'
GROUP BY s.tier ORDER BY s.tier;

-- -----------------------------------------------------------------------------
-- Q3. MARGEM POR CATEGORIA: análise de margem bruta e líquida de frete.
-- -----------------------------------------------------------------------------
SELECT p.category,
       ROUND(SUM(sl.revenue) / 1e6, 2)                                          AS receita_milhoes,
       ROUND(SUM(sl.revenue - sl.qty_shipped * p.standard_cost)
             * 100.0 / SUM(sl.revenue), 1)                                      AS margem_bruta_pct,
       ROUND(SUM(sl.freight_cost) * 100.0 / SUM(sl.revenue), 1)                 AS frete_sobre_receita_pct,
       ROUND(SUM(sl.revenue - sl.qty_shipped * p.standard_cost - sl.freight_cost)
             * 100.0 / SUM(sl.revenue), 1)                                      AS margem_liquida_pct
FROM shipment_line sl JOIN product p USING (product_id)
GROUP BY p.category ORDER BY margem_liquida_pct;

-- -----------------------------------------------------------------------------
-- Q4. MARGEM: análise de Fasteners por modal de transporte.
-- Avalia a relação entre frete e receita em cada modalidade.
-- -----------------------------------------------------------------------------
SELECT c.mode AS modal,
       COUNT(*)                                          AS itens,
       ROUND(SUM(sl.revenue) / 1e6, 2)                   AS receita_milhoes,
       ROUND(SUM(sl.freight_cost) / 1e6, 2)              AS frete_milhoes,
       ROUND(SUM(sl.freight_cost) * 100.0 / SUM(sl.revenue), 0) AS frete_sobre_receita_pct
FROM shipment_line sl
JOIN product p  USING (product_id)
JOIN shipment s USING (shipment_id)
JOIN carrier c  USING (carrier_id)
WHERE p.category = 'Fasteners'
GROUP BY c.mode ORDER BY frete_milhoes DESC;

-- -----------------------------------------------------------------------------
-- Q5. MARGEM por SKU: lista dos SKUs com margem líquida negativa
-- -----------------------------------------------------------------------------
SELECT p.product_code, p.abc_class,
       ROUND(SUM(sl.revenue), 0) AS receita,
       ROUND(SUM(sl.revenue - sl.qty_shipped * p.standard_cost) * 100.0 / SUM(sl.revenue), 1) AS margem_bruta_pct,
       ROUND(SUM(sl.revenue - sl.qty_shipped * p.standard_cost - sl.freight_cost) * 100.0 / SUM(sl.revenue), 1) AS margem_liquida_pct
FROM shipment_line sl JOIN product p USING (product_id)
GROUP BY ALL
HAVING SUM(sl.revenue - sl.qty_shipped * p.standard_cost - sl.freight_cost) < 0
ORDER BY margem_liquida_pct;

-- -----------------------------------------------------------------------------
-- Q6. SAZONALIDADE: volume enviado por mês e índice (média mensal = 1.00)
-- -----------------------------------------------------------------------------
WITH mensal AS (
    SELECT month(s.ship_date) AS mes, SUM(sl.qty_shipped) AS unidades
    FROM shipment_line sl JOIN shipment s USING (shipment_id)
    GROUP BY 1
)
SELECT mes, unidades, ROUND(unidades / AVG(unidades) OVER (), 2) AS indice_sazonal
FROM mensal ORDER BY mes;

-- -----------------------------------------------------------------------------
-- Q7. ESTOQUE: percentual de posições abaixo do ponto de reposição,
-- por categoria e ano.
-- -----------------------------------------------------------------------------
SELECT p.category, year(i.snapshot_date) AS ano,
       ROUND(AVG((i.units_on_hand < i.reorder_point)::INT) * 100, 1) AS pct_abaixo_rop
FROM inventory_snapshot i JOIN product p USING (product_id)
GROUP BY ALL ORDER BY p.category, ano;

-- -----------------------------------------------------------------------------
-- Q8. ESTOQUE: última semana - produtos com falta num armazém e excesso (>3x ROP) noutro
-- -----------------------------------------------------------------------------
WITH ult AS (
    SELECT * FROM inventory_snapshot
    WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM inventory_snapshot)
)
SELECT p.product_code, p.category,
       COUNT(*) FILTER (WHERE units_on_hand < reorder_point)       AS armazens_com_falta,
       COUNT(*) FILTER (WHERE units_on_hand > 3 * reorder_point)   AS armazens_com_excesso
FROM ult u JOIN product p USING (product_id)
GROUP BY ALL
HAVING armazens_com_falta > 0 AND armazens_com_excesso > 0
ORDER BY p.category, p.product_code;
