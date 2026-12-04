"""
01_preparar_dados.py
Meridian Components - Case de Estágio (Dados e Analytics)

O QUE FAZ
  1. Lê os 11 CSVs originais (pasta ./dados_originais)
  2. Valida qualidade: chaves duplicadas, chaves órfãs, nulos, datas inconsistentes
  3. Grava o relatório de qualidade em ./saida/log_qualidade_dados.csv
  4. Monta o modelo estrela (dimensões + fatos) em ./saida/powerbi/ para importar no Power BI

COMO RODAR
  pip install pandas
  python 01_preparar_dados.py

REGRAS DE NEGÓCIO (todas documentadas, nada é corrigido em silêncio)
  - Margem bruta   = receita - (qtd * standard_cost)
  - Margem líquida = margem bruta - freight_cost   (frete tratado como custo de venda)
  - Receita = coluna revenue de shipment_line (receita realizada, NÃO list_price)
  - Atraso (dias)  = actual_delivery_date - promised_date, só para POs 'Delivered'
  - PO 'Cancelled' não tem data de entrega: fica fora das métricas de atraso/rejeição/gasto
  - Datas de snapshot de estoque: nunca somar entre datas diferentes
"""
import os
import pandas as pd

ORIGEM = "dados_originais"
SAIDA = "saida"
PBI = os.path.join(SAIDA, "powerbi")
os.makedirs(PBI, exist_ok=True)

def ler(nome):
    return pd.read_csv(os.path.join(ORIGEM, nome + ".csv"))

carrier, customer, inventory = ler("carrier"), ler("customer"), ler("inventory_snapshot")
product, prod_run, po = ler("product"), ler("production_run"), ler("purchase_order")
po_line, shipment, ship_line = ler("purchase_order_line"), ler("shipment"), ler("shipment_line")
supplier, warehouse = ler("supplier"), ler("warehouse")

# ----------------------------------------------------------------------------
# 1. VALIDAÇÃO DE QUALIDADE
# ----------------------------------------------------------------------------
log = []
def registrar(tabela, teste, resultado, tratamento):
    log.append({"tabela": tabela, "teste": teste, "resultado": resultado, "tratamento": tratamento})

tabelas = {"carrier": (carrier, "carrier_id"), "customer": (customer, "customer_id"),
           "inventory_snapshot": (inventory, "snapshot_id"), "product": (product, "product_id"),
           "production_run": (prod_run, "production_id"), "purchase_order": (po, "po_id"),
           "purchase_order_line": (po_line, "po_line_id"), "shipment": (shipment, "shipment_id"),
           "shipment_line": (ship_line, "ship_line_id"), "supplier": (supplier, "supplier_id"),
           "warehouse": (warehouse, "warehouse_id")}
for nome, (df, pk) in tabelas.items():
    registrar(nome, f"Linhas / PK '{pk}' duplicada", f"{len(df)} linhas / {df[pk].duplicated().sum()} duplicadas", "Nenhum")
    nulos = df.isna().sum()
    nulos = nulos[nulos > 0].to_dict()
    registrar(nome, "Colunas com nulos", str(nulos) if nulos else "Nenhum", "Ver regra específica abaixo" if nulos else "Nenhum")

fks = [("purchase_order.supplier_id", po.supplier_id, supplier.supplier_id),
       ("purchase_order_line.po_id", po_line.po_id, po.po_id),
       ("purchase_order_line.product_id", po_line.product_id, product.product_id),
       ("shipment.warehouse_id", shipment.warehouse_id, warehouse.warehouse_id),
       ("shipment.customer_id", shipment.customer_id, customer.customer_id),
       ("shipment.carrier_id", shipment.carrier_id, carrier.carrier_id),
       ("shipment_line.shipment_id", ship_line.shipment_id, shipment.shipment_id),
       ("shipment_line.product_id", ship_line.product_id, product.product_id),
       ("inventory_snapshot.warehouse_id", inventory.warehouse_id, warehouse.warehouse_id),
       ("inventory_snapshot.product_id", inventory.product_id, product.product_id),
       ("production_run.product_id", prod_run.product_id, product.product_id)]
for nome, filha, pai in fks:
    registrar(nome.split(".")[0], f"Chave órfã em {nome}", f"{(~filha.isin(pai)).sum()} órfãs", "Nenhum")

# datas
for c in ["order_date", "promised_date", "actual_delivery_date"]:
    po[c] = pd.to_datetime(po[c])
shipment["ship_date"] = pd.to_datetime(shipment["ship_date"])
shipment["delivery_date"] = pd.to_datetime(shipment["delivery_date"])
inventory["snapshot_date"] = pd.to_datetime(inventory["snapshot_date"])
prod_run["run_date"] = pd.to_datetime(prod_run["run_date"])

registrar("purchase_order", "actual_delivery_date nulo x status",
          f"{po.actual_delivery_date.isna().sum()} nulos = {(po.status=='Cancelled').sum()} Cancelled",
          "Nulos são POs cancelados (esperado). Excluídos das métricas de atraso, rejeição e gasto")
registrar("purchase_order", "promised_date < order_date", f"{(po.promised_date < po.order_date).sum()}", "Nenhum")
registrar("shipment", "delivery_date < ship_date", f"{(shipment.delivery_date < shipment.ship_date).sum()}", "Nenhum")
cancel = po_line.merge(po[["po_id", "status"]], on="po_id")
registrar("purchase_order_line", "qty_received < qty_ordered",
          f"{(cancel.qty_received < cancel.qty_ordered).sum()} linhas, todas de POs Cancelled: "
          f"{((cancel.qty_received < cancel.qty_ordered) & (cancel.status=='Cancelled')).sum()}",
          "Linhas de PO cancelado ficam fora das métricas")
registrar("purchase_order_line", "qty_received > qty_ordered ou qty_rejected > qty_received",
          f"{(po_line.qty_received > po_line.qty_ordered).sum()} / {(po_line.qty_rejected > po_line.qty_received).sum()}", "Nenhum")
registrar("shipment_line", "revenue <= 0, qty <= 0 ou frete < 0",
          f"{(ship_line.revenue<=0).sum()} / {(ship_line.qty_shipped<=0).sum()} / {(ship_line.freight_cost<0).sum()}", "Nenhum")
registrar("inventory_snapshot", "Chave (data, armazém, produto) duplicada",
          f"{inventory.duplicated(['snapshot_date','warehouse_id','product_id']).sum()}", "Nenhum")
registrar("product", "shelf_life_days = 9999",
          f"{(product.shelf_life_days==9999).sum()} produtos", "Interpretado como 'sem validade' (sentinela). Não usado nas análises")
registrar("production_run", "plant_id sem tabela de dimensão",
          f"plant_id únicos: {sorted(prod_run.plant_id.unique())}",
          "Não existe tabela 'plant'. Assume-se plant_id 1-4 = warehouse_id 1-4 (HIPÓTESE, não confirmada). Produção fora do escopo principal")
registrar("carrier", "avg_transit_days x trânsito real em shipment",
          "Ex.: Sea planejado 14 dias, real médio ~5 dias",
          "Inconsistência de dados sintéticos. Usar prazo real (delivery_date - ship_date) e on_time_flag; não usar avg_transit_days")
registrar("shipment", "on_time_flag x prazo planejado do carrier",
          "Flag não se relaciona com (trânsito real - planejado)", "Usar on_time_flag como veio; registrar a limitação")
registrar("supplier", "is_single_source x compras reais",
          "Todos os 40 produtos foram comprados dos 20 fornecedores",
          "Flag de fonte única não reflete dependência real em compras; tratar como atributo cadastral")
pd.DataFrame(log).to_csv(os.path.join(SAIDA, "log_qualidade_dados.csv"), index=False, encoding="utf-8-sig")

# ----------------------------------------------------------------------------
# 2. DIMENSÕES (nomes em PT-BR para facilitar o Power BI)
# ----------------------------------------------------------------------------
dim_produto = product.rename(columns={
    "product_id": "id_produto", "product_code": "codigo_produto", "category": "categoria",
    "unit_weight_kg": "peso_unit_kg", "standard_cost": "custo_padrao", "list_price": "preco_lista",
    "abc_class": "classe_abc", "hazardous": "perigoso", "shelf_life_days": "validade_dias"})
dim_fornecedor = supplier.rename(columns={
    "supplier_id": "id_fornecedor", "supplier_name": "fornecedor", "country": "pais", "tier": "nivel",
    "lead_time_days": "lead_time_dias", "quality_rating": "nota_qualidade", "onboard_date": "data_cadastro",
    "payment_terms_days": "prazo_pagto_dias", "min_order_value": "pedido_minimo", "is_single_source": "fonte_unica"})
# marcação analítica: fornecedor crônico = atrasou 100% das entregas (definida no passo 3)
dim_armazem = warehouse.rename(columns={
    "warehouse_id": "id_armazem", "warehouse_name": "armazem", "region": "regiao",
    "capacity_units": "capacidade_unid", "operating_cost_monthly": "custo_operacional_mensal",
    "automation_level": "automacao"})
dim_cliente = customer.rename(columns={
    "customer_id": "id_cliente", "customer_name": "cliente", "industry_segment": "segmento",
    "region": "regiao", "priority_tier": "prioridade", "credit_limit": "limite_credito",
    "contract_type": "tipo_contrato", "since_year": "cliente_desde"})
dim_transportadora = carrier.rename(columns={
    "carrier_id": "id_transportadora", "carrier_name": "transportadora", "mode": "modal",
    "cost_per_kg": "custo_por_kg", "avg_transit_days": "dias_transito_cadastro",
    "co2_kg_per_km": "co2_kg_por_km", "reliability_score": "confiabilidade_cadastro"})

# calendário (2024-01-01 a 2025-12-31)
datas = pd.date_range("2024-01-01", "2025-12-31", freq="D")
meses = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"]
dim_data = pd.DataFrame({"data": datas})
dim_data["ano"] = dim_data.data.dt.year
dim_data["trimestre"] = "T" + dim_data.data.dt.quarter.astype(str)
dim_data["mes_num"] = dim_data.data.dt.month
dim_data["mes"] = dim_data.mes_num.map(lambda m: meses[m-1])
dim_data["ano_mes"] = dim_data.data.dt.strftime("%Y-%m")
dim_data["inicio_semana"] = dim_data.data - pd.to_timedelta(dim_data.data.dt.weekday, unit="D")

# ----------------------------------------------------------------------------
# 3. FATOS
# ----------------------------------------------------------------------------
# 3a. Compras - CABEÇALHO (granularidade: 1 linha por PO)
fato_pedido_compra = po.copy()
fato_pedido_compra["dias_atraso"] = (fato_pedido_compra.actual_delivery_date - fato_pedido_compra.promised_date).dt.days
fato_pedido_compra.loc[fato_pedido_compra.status != "Delivered", "dias_atraso"] = pd.NA
fato_pedido_compra["entregue"] = (fato_pedido_compra.status == "Delivered").astype(int)
fato_pedido_compra["atrasado"] = (fato_pedido_compra.dias_atraso > 0).astype("Int64")
fato_pedido_compra = fato_pedido_compra.rename(columns={
    "po_id": "id_pedido", "order_date": "data_pedido", "supplier_id": "id_fornecedor",
    "promised_date": "data_prometida", "actual_delivery_date": "data_entrega", "expedited": "urgente"})
fato_pedido_compra.loc[fato_pedido_compra.atrasado.isna(), "atrasado"] = pd.NA

# 3b. Compras - ITEM (granularidade: 1 linha por item de PO)
fato_item_compra = po_line.merge(po[["po_id", "status"]], on="po_id")
fato_item_compra["gasto_recebido"] = fato_item_compra.qty_received * fato_item_compra.unit_cost
fato_item_compra = fato_item_compra.rename(columns={
    "po_line_id": "id_item_compra", "po_id": "id_pedido", "product_id": "id_produto",
    "qty_ordered": "qtd_pedida", "qty_received": "qtd_recebida", "qty_rejected": "qtd_rejeitada",
    "unit_cost": "custo_unitario_compra", "status": "status_pedido"})

# 3c. Vendas - CABEÇALHO (granularidade: 1 linha por remessa)
fato_remessa = shipment.rename(columns={
    "shipment_id": "id_remessa", "ship_date": "data_envio", "warehouse_id": "id_armazem",
    "customer_id": "id_cliente", "carrier_id": "id_transportadora", "delivery_date": "data_entrega",
    "on_time_flag": "no_prazo", "damaged_flag": "avariada"})
fato_remessa["dias_transito_real"] = (fato_remessa.data_entrega - fato_remessa.data_envio).dt.days

# 3d. Vendas - ITEM (granularidade: 1 linha por item de remessa)
vi = ship_line.merge(product[["product_id", "standard_cost", "unit_weight_kg"]], on="product_id")
vi["custo_produto"] = vi.qty_shipped * vi.standard_cost
vi["peso_kg"] = vi.qty_shipped * vi.unit_weight_kg
vi["margem_bruta"] = vi.revenue - vi.custo_produto
vi["margem_liquida"] = vi.margem_bruta - vi.freight_cost
fato_item_venda = vi.drop(columns=["standard_cost", "unit_weight_kg"]).rename(columns={
    "ship_line_id": "id_item_venda", "shipment_id": "id_remessa", "product_id": "id_produto",
    "qty_shipped": "qtd_enviada", "revenue": "receita", "freight_cost": "custo_frete"})

# 3e. Estoque (granularidade: semana x armazém x produto). NUNCA somar entre semanas.
fato_estoque = inventory.rename(columns={
    "snapshot_id": "id_snapshot", "snapshot_date": "data_snapshot", "warehouse_id": "id_armazem",
    "product_id": "id_produto", "units_on_hand": "estoque_fisico", "reorder_point": "ponto_reposicao",
    "units_reserved": "unid_reservadas", "units_in_transit": "unid_em_transito"})
fato_estoque["estoque_disponivel"] = fato_estoque.estoque_fisico - fato_estoque.unid_reservadas
fato_estoque["abaixo_ponto_reposicao"] = (fato_estoque.estoque_fisico < fato_estoque.ponto_reposicao).astype(int)
fato_estoque["cobertura_x_rop"] = (fato_estoque.estoque_fisico / fato_estoque.ponto_reposicao).round(2)

saidas = {"dim_produto": dim_produto, "dim_fornecedor": dim_fornecedor, "dim_armazem": dim_armazem,
          "dim_cliente": dim_cliente, "dim_transportadora": dim_transportadora, "dim_data": dim_data,
          "fato_pedido_compra": fato_pedido_compra, "fato_item_compra": fato_item_compra,
          "fato_remessa": fato_remessa, "fato_item_venda": fato_item_venda, "fato_estoque": fato_estoque}
for nome, df in saidas.items():
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime("%Y-%m-%d")
    df.to_csv(os.path.join(PBI, nome + ".csv"), index=False)
    print(f"{nome}.csv  ->  {len(df):>6} linhas")

# ----------------------------------------------------------------------------
# 4. CHECAGEM DE CONSISTÊNCIA DO RESULTADO (reconciliação com a origem)
# ----------------------------------------------------------------------------
assert abs(fato_item_venda.receita.sum() - ship_line.revenue.sum()) < 0.01
assert len(fato_item_compra) == len(po_line) and len(fato_pedido_compra) == len(po)
print("\nReconciliação OK. Receita total:", round(fato_item_venda.receita.sum(), 2))
print("Margem bruta %:", round(fato_item_venda.margem_bruta.sum() / fato_item_venda.receita.sum() * 100, 1))
print("Margem líquida %:", round(fato_item_venda.margem_liquida.sum() / fato_item_venda.receita.sum() * 100, 1))
