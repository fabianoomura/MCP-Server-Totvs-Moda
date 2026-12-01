# Glossário de campos — nomes que confundem

A API V2 do TOTVS Moda nem sempre usa o nome de campo "óbvio". Esta página lista
os campos reais das respostas mais consultadas, com foco nos que costumam ser
errados ao usar `fields=[...]`.

> A partir da v3.11, quando um nome em `fields=` não existe na resposta, a tool
> devolve um aviso em `_fieldsWarning` (em vez de simplesmente retornar vazio).

---

## Notas fiscais — `totvs_search_fiscal_invoices`

| Quer | Campo real | Observação |
|------|-----------|-----------|
| Valor da nota | `totalValue` | **não** é `value` |
| Valor dos produtos | `productValue` | |
| Status SEFAZ | `eletronic.electronicInvoiceStatus` | aninhado; valores: `Authorized`, `Canceled`, `Denied`… |
| Chave de acesso | `eletronic.accessKey` | aninhado |
| Nome da operação | `operatioName` | typo herdado da API (sem o 2º "o") |
| Situação da NF | `invoiceStatus` | `Issued`, `Canceled`, `Normal`… |
| Data de emissão | `issueDate` / `invoiceDate` | |

### Itens da NF (`expand=items`)

Os valores **por item** só vêm com `expand=items`, e usam nomes próprios:

| Quer | Campo real |
|------|-----------|
| Valor líquido do item | `items.netValue` |
| Valor unitário líquido | `items.unitNetValue` |
| Valor bruto / unitário bruto | `items.grossValue` / `items.unitGrossValue` |
| Código / descrição | `items.code` / `items.name` |

> `totvs_invoice_360` (visão compacta) **não** traz valor por item — use
> `search_fiscal_invoices` com `expand=items` para os valores.

---

## Contas a receber — `totvs_search_receivable_documents`

| Quer | Campo real |
|------|-----------|
| Valor da parcela | `installmentValue` |
| Valor pago | `paidValue` |
| Vencimento | `expiredDate` |
| Data de liquidação | `settlementDate` (nulo = em aberto) |
| Situação | `status` (1=Normal, 2=Devolvido, 3=Cancelado, 4=Quebrado) |
| Lado (venda x caixa) | `billingType` (1/2 = venda, 3/4 = recebimento) |
| Portador | `bearerName` / `bearerCode` |

> **Não some venda + recebimento.** A busca retorna dois lados: o título da
> **venda** (`billingType` 1/2 — é o "a receber") e o **recebimento** de caixa
> (`billingType` 3/4 — a entrada do dinheiro). Somar os dois duplica o valor.
> Em aberto ≈ lado venda com `settlementDate == null` e `paidValue == 0`.
>
> Passe `withStatusFlags=true` para a tool já marcar `billingSide`,
> `isOpen`/`isSettled`/`openValue` e devolver `receivableSummary`
> `{open, settled, receiptSide}` com os lados separados.

---

## Contas a pagar — `totvs_search_payable_duplicates`

| Quer | Campo real |
|------|-----------|
| Valor da duplicata | `duplicateValue` |
| Valor pago | `paidValue` |
| Vencimento | `dueDate` |
| Liquidação | `settlementDate` |
| Despesa / centro de custo | `expense[].expenseName` / `expense[].costCenterCode` |
| Situação | `status` (N=Normal, C=Cancelada, A=Agrupada…) |

> **Limite de página:** `duplicates/search` recusa `pageSize` acima de **100**
> (`400 FieldValueGreaterThan`). O contas a receber aceita 500. Em listagens de
> resposta, `totalItems` é o tamanho da página, não o total: pagine por `hasNext`.

---

## Pedidos de venda — `totvs_search_orders`

| Quer | Campo real |
|------|-----------|
| Valor do pedido | `totalValue` |
| Situação | `orderStatus` |
| Itens (`expand=items`) | `items.productCode`, `items.name`, `items.quantity`, `items.price`, `items.totalValue` |

---

## Preços / custos — `totvs_search_product_prices` / `_costs`

| Quer | Campo real |
|------|-----------|
| Preço | `prices[].price` |
| Preço promocional | `prices[].promotionalPrice` |
| Nome da tabela | `prices[].priceName` |
| Custo | `costs[].cost` (com `costs[].costName`) |

---

## Transações — `totvs_create_transaction`

| Campo | Observação |
|-------|-----------|
| `transactionCode` | Gerado pela API — não informar (é descartado se enviado) |
| `items[].value` | Valor unitário bruto; em acerto de estoque use o **custo** |
| `totalAmountTransaction` | Soma de `quantity * value` dos itens (conferência) |
| `status` | `TransactionStatusType`: 1=Em andamento (default), 2=BlockedForBilling, 3=InExternalProcess, 4=InExternalEdition |
| `operationCode` | Acerto sem fiscal: 4 (AJUSTE ESTOQUE ENTRADA) / 528 (RETIRADA AJUSTE) |

---

## Ordem de produção — `totvs_create_production_order`

| Campo | Observação |
|-------|-----------|
| `status` | Só 5 (Bloqueada) ou 10 (Aguardando liberação) na inclusão |
| `personCode` | Cliente da OP (quem encomenda), obrigatório |
| `items[].productCode` / `barCode` | Um ou outro, nunca os dois |
| `materials[].quantityConsumption` | Consumo **unitário**: a API multiplica pela quantidade do item. Use `totalQuantityConsumption` para informar o total (um ou outro) |
| `services[].quantity` / `totalQuantity` | Mesma regra: unitário ou total |
| `programming` | `programmingCode` (programação existente) **ou** `locations[]`; `branchCode` assume a empresa da OP |
| `programming.locations[]` | Locais que não estão na engenharia da referência derrubam a inclusão inteira com `ORA-02291 ... PCP_OPG_CDF_PROP – parent key not found` (visto na mooui em 18/11/2026: OP do 16249 com os locais de outra referência). Sem `programming` a OP entra (ex.: OP 4576) e a programação é feita depois no ERP |
| `materials` | Opcional: a API aceita OP sem matéria-prima |
| `observations[]` | O ERP grava em maiúsculas e sem acento |

---

## Filtros de data

Filtros de período exigem `start < end`. Para "vence hoje", passe a **mesma
data** em início e fim — desde a v3.11 a tool expande automaticamente para o dia
inteiro (`00:00:00`/`23:59:59`). Antes disso, use o horário explícito.

## Kardex (`totvs_get_kardex_movement`)

- `balanceType` é obrigatório na API (`400 Empty field BalanceType`); a tool manda `1` (FÍSICO) por padrão.
- Intervalo máximo de 180 dias entre `startDate` e `endDate`.
- É a única leitura que mostra saída **sem nota** (ex.: op 1528 RETIRADA AJUSTE). Para explicar furo de estoque, olhar o kardex primeiro.
