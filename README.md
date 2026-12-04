# Meridian Components: análise da cadeia de suprimentos (case de estágio)

Análise de fornecedores e compras, rentabilidade e portfólio, gestão de estoque e sazonalidade, utilizando Python, SQL (DuckDB) e Power BI.

![Resumo executivo](imagens/pagina1_resumo.png)

**Dataset:** Meridian Supply Chain Dataset (Kaggle). Base sintética, empresa fictícia, período de 2024 a 2025, composta por 11 tabelas.

## Resumo dos resultados

Escopo: três frentes aprofundadas (fornecedores e compras, margem e portfólio, estoque e sazonalidade). Produção, clientes e logística foram usados apenas como apoio.

1. **Margem:** Fasteners (Fixadores) tem margem bruta de 46,3%, mas o frete consome 119% da receita, resultando em margem após frete de −72,9% (prejuízo de cerca de 3,3 milhões). O Air (Aéreo) representa 25% dos itens da categoria e 75% do seu frete. Por modal, apenas Rail (+10,2%) e Sea (+23,9%) apresentam resultado positivo em Fasteners.
2. **Fornecedores:** SUP-04, SUP-11 e SUP-17 atrasaram 100% dos pedidos entregues (7,6 dias em média). Cada nível (A, B e C) possui exatamente um fornecedor nessa condição, de modo que o nível do fornecedor não indica pontualidade. A taxa de rejeição é praticamente igual entre os níveis (cerca de 2,4%).
3. **Estoque:** a demanda é sazonal (índice 0,64 em agosto e 1,38 em outubro), mas o ponto de reposição é constante no tempo. A proporção de posições abaixo do ponto passou de 10% (1º trimestre de 2024) para 24% (4º trimestre de 2025), e em Hydraulics (Hidráulicos) de 23% para 39%.

## Prévia do relatório

![Margem e portfólio](imagens/pagina2_margem.png)

![Fornecedores](imagens/pagina3_fornecedores.png)

![Estoque e sazonalidade](imagens/pagina4_estoque.png)

![Premissas e limitações](imagens/pagina5_premissas.png)

> Os dados e os códigos estão em inglês (nomes originais do dataset); o relatório do Power BI usa termos em português. Correspondência das categorias e modais:
>
> | Dados / código | Relatório |
> |---|---|
> | Fasteners | Fixadores |
> | Hydraulics | Hidráulicos |
> | Bearings | Rolamentos |
> | Electronics | Eletrônicos |
> | Casings | Carcaças |
> | Air / Road / Rail / Sea | Aéreo / Rodoviário / Ferroviário / Marítimo |

## Conteúdo do repositório

| Arquivo | O que é |
|---|---|
| `Meridian_Supply_Chain.pbix` | Relatório do Power BI (5 páginas) |
| `Meridian_Supply_Chain_relatorio.pdf` | Versão em PDF do relatório |
| `Meridian_Apresentacao.pptx` | Apresentação executiva (10 slides) |
| `01_preparar_dados.py` | Valida os dados e gera o modelo estrela em CSV |
| `02_analises.sql` | Script SQL com 8 consultas de análise e conferência |
| `executar_analises.py` | Executa as consultas do arquivo SQL utilizando DuckDB |
| `README.md` | Este documento: reprodução, regras de cálculo, tratamentos e limitações |
| `LICENSE` | Licença MIT, aplicada ao código deste repositório |
| `.gitignore` | Arquivos ignorados pelo Git (banco DuckDB gerado localmente, caches do Python) |
| `dados_originais/` | Os 11 arquivos CSV originais do Kaggle, com os nomes preservados |
| `saida/log_qualidade_dados.csv` | Relatório dos testes de qualidade e tratamentos aplicados |
| `saida/powerbi/` | As 11 tabelas do modelo dimensional (6 dimensões e 5 fatos) |
| `imagens/` | Capturas das 5 páginas do relatório, usadas neste README |
| `Meridian_tema_powerbi.json` e `icones/` | (Opcional) Tema de cores, ícones e logotipo usados no relatório |

## Como reproduzir

1. Os 11 arquivos CSV originais já estão na pasta `dados_originais/`. Se preferir baixá-los novamente, use o dataset no Kaggle e preserve os nomes originais.
2. Instale Python 3.9 ou superior e as dependências do projeto:

   ```bash
   pip install pandas duckdb
   ```

3. Execute a preparação dos dados:

   ```bash
   python 01_preparar_dados.py
   ```

   O script gera `saida/log_qualidade_dados.csv` e os arquivos CSV em `saida/powerbi/`. Ao final, apresenta a mensagem "Reconciliação OK".

4. Execute as consultas SQL para visualizar os resultados das análises:

   ```bash
   python executar_analises.py
   ```

   O script utiliza o DuckDB para executar as consultas do arquivo `02_analises.sql`. Na primeira execução, cria localmente o arquivo `meridian.duckdb` (ignorado pelo Git).

5. No Power BI Desktop, importe os arquivos da pasta `saida/powerbi/`. Em **Arquivo > Opções e configurações > Opções > Arquivo atual > Configurações regionais**, escolha **Inglês (Estados Unidos)** como localidade de importação, pois os CSVs utilizam ponto como separador decimal.

6. Alternativamente, abra `Meridian_Supply_Chain.pbix`, que já contém os dados importados e o modelo pronto. Se o Power BI não encontrar as fontes ao clicar em **Atualizar**, ajuste a origem em **Transformar dados > Editar parâmetros > CaminhoPasta**, apontando para a pasta `saida/powerbi/` local.

## Modelo de dados (esquema estrela)

**Dimensões:** `dim_produto`, `dim_fornecedor`, `dim_armazem`, `dim_cliente`, `dim_transportadora` e `dim_data`.

**Tabelas fato:**
- `fato_pedido_compra`: uma linha por pedido de compra.
- `fato_item_compra`: uma linha por item de pedido de compra.
- `fato_remessa`: uma linha por remessa.
- `fato_item_venda`: uma linha por item de remessa.
- `fato_estoque`: uma linha por data de snapshot, armazém e produto.

**Relacionamentos:** relacionamentos muitos para um, com direção de filtro da dimensão para a tabela fato. As datas de pedido (`data_pedido`), envio (`data_envio`) e snapshot (`data_snapshot`) relacionam-se com `dim_data`. Fornecedor, cliente, transportadora, armazém e produto relacionam-se às respectivas tabelas fato.

Também existem relacionamentos entre `fato_remessa` e `fato_item_venda`, por `id_remessa`, e entre `fato_pedido_compra` e `fato_item_compra`, por `id_pedido`.

Os dados de cabeçalho e de item permanecem em tabelas separadas para preservar a granularidade correta das análises: atraso e pontualidade no nível do pedido; receita, frete e rejeição no nível do item.

## Regras de cálculo

- **Receita:** coluna `revenue` de `shipment_line`, representando a receita realizada. No dataset, equivale à quantidade multiplicada pelo preço de lista; portanto, não há descontos registrados.
- **Margem bruta:** receita menos quantidade enviada multiplicada por `standard_cost`.
- **Margem após frete:** margem bruta menos `freight_cost`. **No relatório e na apresentação, essa métrica aparece com o nome "margem líquida".** Ela não representa necessariamente a margem líquida contábil, pois não contempla todos os demais custos da operação.
- **Atraso (dias):** data real de entrega menos data prometida, considerando apenas pedidos com status `Delivered`. Um pedido é considerado atrasado quando o resultado é maior que zero.
- **Taxa de rejeição:** quantidade rejeitada dividida pela quantidade recebida, considerando pedidos entregues.
- **Estoque:** proporção de posições de estoque com estoque físico abaixo do ponto de reposição (`reorder_point`). Unidades de snapshots de datas diferentes não devem ser somadas.
- **Índice sazonal:** unidades enviadas em cada mês, considerando 2024 e 2025 em conjunto, divididas pela média mensal do período.
- **Fornecedor crônico:** fornecedor com atraso em 95% ou mais dos pedidos entregues. SUP-04, SUP-11 e SUP-17 apresentaram 100% de pedidos entregues com atraso na base analisada.
- **Cenário de frete:** substitui o frete dos itens de Fasteners enviados por Air pelo frete por kg observado na própria categoria no modal alternativo (Road, Rail ou Sea). Não considera diferenças de prazo de entrega.

## Tratamentos e inconsistências

Nenhum problema foi corrigido silenciosamente. As ocorrências foram registradas no relatório de qualidade.

- **Chaves primárias duplicadas e chaves órfãs:** nenhuma ocorrência identificada nas 11 tabelas.
- **Valores nulos:** o campo `actual_delivery_date` apresenta 193 valores nulos, correspondentes a pedidos cancelados. Esses pedidos ficam fora das métricas de atraso, rejeição e gasto. Os 478 itens com quantidade recebida inferior à quantidade pedida pertencem a pedidos cancelados.
- **Nomes de colunas:** os nomes reais das colunas nos arquivos CSV diferem do dicionário apresentado no enunciado. Foram utilizados os nomes presentes nos arquivos originais.
- **Identificação de plantas:** não existe uma tabela de plantas. A correspondência entre `plant_id` (1 a 4) e `warehouse_id` (1 a 4) é uma hipótese não confirmada; por isso, a produção ficou fora do escopo principal.
- **Prazo de trânsito:** o prazo médio cadastrado nas transportadoras não corresponde ao prazo real observado nas remessas. Por exemplo, o modal Sea apresenta 14 dias no cadastro, contra aproximadamente 5 dias no trânsito real; o prazo real é de cerca de 5 dias em todos os modais. Foi utilizado o prazo real calculado pelas datas de envio e entrega, além do campo `on_time_flag` conforme disponibilizado.
- **Fonte única:** o campo `is_single_source` não reflete a dependência real de compras, pois todos os 40 produtos foram adquiridos dos 20 fornecedores.
- **Validade dos produtos:** o valor `9999` em `shelf_life_days`, presente em 8 produtos, foi interpretado como indicador de ausência de validade e não foi utilizado nas análises.
- **Custo de compra:** o custo médio de compra é aproximadamente 2,5% superior ao `standard_cost`. As margens calculadas utilizam o custo padrão e podem estar levemente superestimadas.
- **Custo de frete (validado):** o `freight_cost` é atribuído por item de remessa. Não existe campo de frete no cabeçalho da remessa, o valor de cada item corresponde à quantidade multiplicada pelo peso unitário e pelo custo por kg da transportadora, com variação de 0,8 a 1,3 vez (média de 1,05), e não há valores de frete repetidos entre os itens de uma mesma remessa.
- **Diferença de arredondamento:** o SKU FAS-02 apresenta margem após frete de −172,3% na consulta SQL e −172,4% no Power BI, por diferença de arredondamento.

## Limitações

- O dataset é sintético e representa uma empresa fictícia. Os resultados são válidos dentro desse contexto. A moeda não foi informada na base.
- Não há dados de distância de rota; portanto, não foi possível calcular as emissões totais de CO₂.
- Não há dados de demanda não atendida; assim, não é possível mensurar vendas perdidas por ruptura de estoque.
- A base possui apenas 20 fornecedores e 4 transportadoras. As relações entre nível, qualidade, atraso e rejeição são associações indicativas, não evidências de causalidade. O nível C possui apenas 3 fornecedores.
- A unidade de `capacity_units` dos armazéns não está confirmada. Indicadores de ocupação acima de 100% devem ser interpretados com cautela.
- O cenário de substituição do modal Air por Road, Rail ou Sea é uma estimativa e não considera diferenças de prazo de entrega. A margem após frete resultante é de cerca de +2% a +3% (Road) e de +9% a +24% (Rail ou Sea, aplicado a toda a categoria).
- Produção, clientes e indicadores adicionais de nível de serviço não foram explorados no escopo principal.
- A margem após frete não contempla todos os custos necessários para representar a rentabilidade líquida contábil.

## Validação cruzada e teste de reprodução

Os principais números foram conferidos por três rotas independentes: Python (pandas), SQL (DuckDB) e Power BI (medidas DAX).

O projeto foi copiado para outro diretório e executado novamente, sem depender da pasta original. Foram executados os seguintes comandos:

```bash
python 01_preparar_dados.py
python executar_analises.py
```

Ambos finalizaram sem erros. A preparação dos dados gerou as 11 tabelas do modelo dimensional, e a reconciliação da receita foi concluída com sucesso. As consultas SQL também foram executadas e retornaram os resultados esperados.

Para reproduzir o projeto em outro ambiente, é necessário ter Python 3.9 ou superior, instalar as dependências (`pandas` e `duckdb`) e disponibilizar os 11 CSVs originais na pasta `dados_originais/`.

## Licença

- **Código** (scripts Python e SQL deste repositório): licença MIT, conforme o arquivo `LICENSE`.
- **Dados** (`dados_originais/`): pertencem ao autor do dataset no Kaggle e seguem a licença definida na página original. Os arquivos em `saida/` são derivados desses dados.

## Autor

Alexsandro Nogueira · [GitHub](https://github.com/alexsantoswe)
