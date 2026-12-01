# Changelog

## [3.13.4] - 2026-12-01

### Docs
- `totvs_create_production_order`: a descrição de `programming` e o `docs/FIELDS.md`
  avisam que um local fora da engenharia da referência derruba a inclusão inteira
  (`ORA-02291 PCP_OPG_CDF_PROP`). Visto ao vivo na OP do 16249; sem `programming` a
  OP entrou (4576). Também registrado: OP sem matéria-prima é aceita, e a
  observação é gravada em maiúsculas e sem acento.

## [3.13.3] - 2026-12-01

### Fixed
- `totvs_get_kardex_movement` falhava sempre com `400 Empty field BalanceType`:
  a API exige o tipo de saldo. Agora envia `balanceType=1` (FÍSICO) por padrão e
  aceita `balanceType` no schema. Testado ao vivo (só leitura) — mostra saídas sem
  nota, como a op 1528 "RETIRADA AJUSTE (ESTOQUE)".

## [3.13.2] - 2026-11-25

### Fixed
- `totvs_update_order_header` declarava campos que o `POST /sales-order/v2/header`
  não tem (`paymentConditionCode`, `representativeCode`, `observation`) e não
  declarava os que tem. Schema alinhado ao Swagger Sales Order 2.8.35:
  `averagePaymentPeriod`, `operationCode`, `priceTableCode`, `priorityCode`, com o
  pedido por `orderCode` ou `orderId`. A tool exige um dos dois identificadores e
  ao menos um campo a alterar, e manda só os campos do contrato.
- A descrição avisa que a previsão de faturamento da capa não muda por essa rota
  (só entra na inclusão); a do item muda em `totvs_update_order_items_additional`.

## [3.13.1] - 2026-11-24

### Fixed
- `totvs_search_orders` não declarava `orderIdList` nem `customerOrderCodeList`
  no schema (o código já repassava os dois para o filtro). Sem o tipo, o cliente
  mandava a lista como texto e a API recusava com `400 The JSON value could not be
  converted to List<String>`. Os dois agora são `string[]`. Testado direto na API:
  `orderIdList` acha o pedido pelo `orderId` da inclusão e devolve vazio para um
  que não existe; `customerOrderCodeList` também filtra.

## [3.13.0] - 2026-11-16

### Added
- `totvs_create_production_order` (⚠️ escrita): inclui ordem de produção pelo
  `POST /production-order/v2/orders`, recém-liberado na API. Aceita itens com
  matérias-primas e serviços, programação (por código ou por locais), pedidos
  de venda vinculados, classificações e observações. O número da OP é gerado
  pela API.
- A tool rejeita, antes de chamar a API, os pares que o contrato trata como
  exclusivos: `productCode` x `barCode` (item e matéria-prima),
  `quantityConsumption` x `totalQuantityConsumption`, `quantity` x
  `totalQuantity` (serviço) e `programmingCode` x `locations`.
- Após incluir, invalida o cache de `totvs_open_production_orders`.

### Notes
- O endpoint ainda não está no Swagger local (`json/ordem de producao.json`),
  então a matriz `docs/API_ENDPOINT_MATRIX.*` não lista o caminho. O contrato
  veio da documentação de liberação da TOTVS.

### Tests
- Cobertura do contrato completo, do default de `programming.branchCode` e de
  cada par exclusivo rejeitado. Suite agora possui 282 testes.

## [3.12.3] - 2026-11-08

### Fixed
- `totvs_cash_flow_forecast` e `totvs_overdue_financial_summary` devolviam
  **contas a pagar = 0** em qualquer base: pediam `pageSize` 500 e o
  `accounts-payable/duplicates/search` só aceita até 100 (`400
  FieldValueGreaterThan`). O erro era engolido e o lado a pagar saía vazio,
  deixando o fluxo de caixa positivo e a posição vencida sem fornecedores.
- As duas tools agora leem **todas as páginas** seguindo `hasNext` (antes só a
  página 1). O contas a pagar usa páginas de 100; o a receber, de 500.
- Lado que falha ou para no limite de páginas vem com total `null` e o motivo
  em `warnings[]`, em vez de um zero que parece verdadeiro. O cache não guarda
  resultado com aviso.
- O fluxo de caixa passa a usar o **saldo em aberto** do título (valor − pago);
  parcelas já liquidadas dentro da janela não somam mais.
- A posição vencida ignora títulos com vencimento posterior a `asOfDate`.

### Added
- `totvs_cash_flow_forecast`: `payableByExpense` (maiores despesas a pagar),
  `receivableByBillingType`, `receivableStatus`/`payableStatus`, `maxPages`, `topN`.
- `totvs_overdue_financial_summary`: `byBillingType` e `byBearer` no a receber
  (separa título em carteira de cobrança bancária), status de leitura por lado,
  `maxPages`, e nome de cliente/fornecedor preenchido pelo cadastro de pessoa
  quando o título não traz.

### Tests
- Regressões para página de 100 no a pagar, erro virando `null`, lista
  incompleta, saldo em aberto, quebra por tipo/portador e nomes.

## [3.12.2] - 2026-10-27

### Fixed
- `totvs_create_transaction` agora declara no schema o contrato real do
  `InsertCompleteTransactionCommand` (`operationCode`, `customerCode`/
  `customerCpfCnpj`, `sellerCode`, `paymentConditionCode`,
  `totalAmountTransaction`, `items[]`, `observations[]`). O schema antigo exigia
  `transactionCode`, que é gerado pela API.
- `transactionCode` deixa de ser enviado no corpo; `status` assume `1`
  (Em andamento) quando não informado.
- Descrição da tool marcada como `⚠️ ESCRITA`, com o uso típico de acerto de
  estoque sem fiscal (operações 4 e 528).

## [3.12.1] - 2026-07-02

### Fixed
- `totvs_create_or_update_individual_customer` e
  `totvs_create_or_update_legal_customer` agora declaram no schema o contrato
  real dos DTOs (`phones[]`, `emails[]`, `addresses[]`, `classifications[]`,
  `observations[]`, `branchInsertCode`). Campos fora do schema chegavam como
  string pelo cliente MCP e a API rejeitava com erro de conversão JSON.
- Aliases planos (`email`, `phone`, `branchCode`, `corporateName`) passam a
  ser convertidos para o contrato real (`emails[]`, `phones[]`,
  `branchInsertCode`, `name`) em vez de enviados crus e ignorados pela API.
- `totvs_create_or_update_legal_customer` agora carrega a anotação de escrita;
  o perfil `leitura` a expunha indevidamente.

### Tests
- Adicionada cobertura para conversão de aliases e repasse das listas do DTO.
- Suite agora possui 261 testes.

## [3.12.0] - 2026-06-17

### Added
- `totvs_search_promotions` para consultar promoções por filial, código,
  classificação, situação e período.

### Fixed
- Corrigido o contrato de `totvs_update_promotion_price` para enviar
  `branchCode`, `promotionCode` e `items[]` com `productCode` e
  `promotionValue`.
- Mantido `promotionPrice` como alias compatível de `promotionValue`.

### Tests
- Adicionados testes de consulta e atualização de promoções.
- Suite agora possui 257 testes.

## [3.11.1] - 2026-06-17

### Changed
- Documentadas as convenções de DX da série 3.11 nas instruções do servidor,
  em `AGENTS.md`, `CLAUDE.md` e `docs/FIELDS.md`.
- As instruções de conexão agora explicam normalização de datas, avisos de
  campos inválidos, arquivos grandes, contas a receber e visões compactas.

## [3.11.0] - 2026-06-17

### Added
- Arquivos grandes de DANFE e imagens passam a ser salvos localmente por
  padrão, com `returnBase64` como opt-in.
- Filtros com a mesma data inicial e final são expandidos automaticamente para
  o dia inteiro.
- `apply_fields` passa a retornar `_fieldsWarning` para campos desconhecidos.
- `totvs_invoice_360` enriquece produtos com valores dos itens da nota.
- `withStatusFlags` adiciona indicadores e resumo às contas a receber.

### Fixed
- Contas a receber agora separam o lado da venda (`billingType` 1/2) do lado
  de recebimento/caixa (3/4), evitando totais duplicados.

### Tests
- Adicionada cobertura para arquivos, datas, campos, enriquecimento 360 e
  separação dos lados de contas a receber.
- Suite passou de 224 para 253 testes.

## [3.10.0] - 2026-06-16

### Added
- Connect-time server instructions: `_build_connect_instructions()` is wired into
  `InitializationOptions.instructions`, so MCP clients receive a lean usage guide
  (fundamental rules, write-confirmation policy, preference for composite tools,
  how to start) at the `initialize` handshake — no tool call needed. The full guide
  remains on-demand via `totvs_get_instructions`.

### Changed
- Removed superseded status/roadmap/improvement docs (`PROJECT_STATE`, `START`,
  `ROADMAP`, `AVANCOS_v3.9`, `MELHORIAS_v3.9`) and obsolete/private notes
  (`MIGRATION_v3.0`, `01_ajustes_pontuais`, `02_evolucao_projeto`).
- `docs/README.md` rewritten to point to `CHANGELOG`/git for current state instead
  of stale status docs.
- README documented test count bumped 222 -> 224.

## [3.9.1] - 2026-06-13

### Changed
- Moved all 209 tool schemas from `server.py` into their respective `tools/*.py` domain modules as `TOOLS` and `ROUTES` constants.
- `server.py` now aggregates tools from modules via imports, reduced from ~2700 lines to ~860 lines.
- Tool order, schemas and routing remain byte-for-byte identical (verified by SHA-256 hash).

### Tests
- Added `tests/test_tools_snapshot.py` with 4 tests: tool count, name order, schema hash equivalence and duplicate detection.
- Suite now has 224 tests.

## [3.9.0] - 2026-06-12

### Added
- Tool exposure profiles via `TOTVS_PROFILE`: `completo`, `leitura`, `vendedor`, `financeiro` and `gestor`.
- `TOTVS_TOOLS_EXTRA` and `TOTVS_TOOLS_EXCLUDE` to tune individual tools over any profile.
- Defense-in-depth profile enforcement in `handle_call_tool`, not only in tool listing.
- Regression tests for profile filtering, cache invalidation and TOOLS/ROUTING parity.
- `dev` optional dependency group with pytest, pytest-asyncio and respx.
- v3.9 progress document in `docs/AVANCOS_v3.9.md`.

### Fixed
- Added double-checked `asyncio.Lock` around OAuth token refresh to avoid concurrent token storms.
- Invalidated response cache after successful write operations in sales order, product, person and voucher tools.
- Replaced deprecated `datetime.utcnow()` usage with timezone-aware UTC timestamps.
- Marked MD5 cache-key hashing as non-security usage with `usedforsecurity=False`.
- Aligned `.env.example` Analytics default with the server behavior (`false` unless explicitly enabled).

### Tests
- Suite now has 222 tests.
- Verified with `pytest tests/ -q`.
- Verified with `pytest tests/ -q -W error::DeprecationWarning`.

## [3.8.3] - 2026-05-27

### Fixed
- Updated `totvs_pay_invoices` guidance for bank-account settlements: zero optional amount fields (`interestValue`, `discountValue`, `grossUpValue`, `expensesValue`) are omitted because the TOTVS API rejects them as explicit zero values.

### Tests
- Added regression coverage for zero-value cleanup in receivable invoice payment payloads.

## [3.8.2] - 2026-05-27

### Fixed
- Fixed `totvs_upload_product_image` to map `imageBase64`/`fileName` to the real `Base64`/`Name` upload contract.

### Tests
- Added regression coverage for product image upload body serialization.

## [3.8.1] - 2026-05-27

### Fixed
- Fixed `totvs_search_product_images` to send search criteria inside `filter`, matching the real `/image/v2/product/search` contract.
- Excluded local image/XML test output folders from Git and package builds.

### Tests
- Added regression coverage for product image search body serialization.

## [3.8.0] - 2026-05-27

### Added
- Executive/commercial aggregators: `totvs_sales_by_representative` and `totvs_sales_by_channel`.
- Financial manager aggregators: `totvs_overdue_financial_summary` and `totvs_cash_flow_forecast`.
- Production/PCP stock aggregator: `totvs_product_stock_by_kind_summary` for finished goods, raw materials and bulk materials.

### Tests
- Added contract tests for the new aggregator tools; suite now has 209 tests.

## [3.7.6] - 2026-05-27

### Changed
- Updated README with current operational behavior for context cache, price/cost code discovery and historical lookback defaults.
- Corrected the advertised local test count to 204 tests.
- Kept private planning/checklist docs out of the public repository.

## [3.7.5] - 2026-05-27

### Changed
- Added MCP annotations to high-risk write tools so compatible clients can surface destructive/open-world metadata.
- Added upper bounds for critical runtime dependencies (`mcp<2.0.0`, `httpx<0.28.0`).
- Updated point-adjustment docs with current status, completed items and remaining follow-ups.
- Aligned the advertised MCP server version with the package version.

## [3.7.4] - 2026-05-25

### Changed
- Updated the public MCP configuration example to use a generic `TOTVS_ENV_FILE` + `.env` setup instead of credentials directly in `mcp.json`.
- Clarified that the project is not tied to a specific company or machine path.

## [3.7.3] - 2026-05-25

### Added
- Optional `.env` loader for MCP clients that start outside the project directory.
- `TOTVS_ENV_FILE` to point at a specific credentials file.
- `TOTVS_DOTENV_OVERRIDE=true` to let `.env` replace stale inherited environment variables.

### Tests
- Added dotenv loader tests; suite now has 204 tests.

## [3.7.2] - 2026-05-25

### Changed
- Improved startup instructions for AI clients: `totvs_get_context` may return cached data and must not be used as the only real-time authentication check.
- Documented `InvalidUserPassword` troubleshooting when cached context works but live tools fail.
- Strengthened tool-selection guidance so "vendas de hoje/hj" uses `totvs_sales_today_summary` instead of customer statistics tools.

## [3.7.1] - 2026-05-24

### Changed
- Removed raw Swagger exports from the public repository and package source distribution.
- Moved strategy/roadmap/performance notes out of public version control.
- Updated public docs to clarify that only the derived endpoint matrix is published.

## [3.7.0] - 2026-05-24

### Added
- Optional Analytics gateway with `totvs_analytics_call`, enabled only with `TOTVS_ENABLE_ANALYTICS=true`.
- Full Swagger path coverage in the endpoint harness: `251/251` endpoints mapped.
- Remaining non-Analytics endpoints mapped for General, Image, Seller, Product, Product Engineering, Purchase Order, Sales Order and Person.
- Contract tests for the new endpoints and the optional Analytics gateway.

### Changed
- `customer_360` now injects branch defaults in its internal sales-order search.
- `customer_360` now calculates first/last purchase dates by actual order date instead of trusting API order.
- Pending material consumption now validates required material/classification filters before calling the API.
- Documentation refreshed for endpoint coverage, testing status and optional Analytics behavior.

### Tests
- Test suite expanded to 202 tests.

## [3.6.0] - 2026-05-24

### Added
- Endpoint harness generated from local Swagger files with coverage matrix in `docs/API_ENDPOINT_MATRIX.md`.
- Agent endpoint harness guide in `docs/AGENT_ENDPOINT_HARNESS.md`.
- Product auxiliary read endpoints:
  - `totvs_get_product_additional_field_types`
  - `totvs_get_product_classification_types`
  - `totvs_get_product_composition_group_product`
  - `totvs_get_product_composition_product`
  - `totvs_get_product_instruction_items`
  - `totvs_get_product_price_table_scales`
  - `totvs_get_product_grouper_configurations`
- Product Engineering, Material Request, Product Prototype, Logistics and Person coverage expanded.

### Changed
- Endpoint coverage increased to `169/251`.
- Product coverage increased to `38/42`.
- Upsert behavior documented/tested for TOTVS create/update split flows.

### Tests
- Test suite expanded to 176 tests.

## [3.5.0] - 2026-05-22

### Added
- Fast 360 aggregators: `totvs_product_360`, `totvs_raw_material_360`, `totvs_order_360`, `totvs_invoice_360`.
- Operational shortcuts: `totvs_sales_today_summary`, `totvs_new_customers_today`.
- Fast open-order aggregators: `totvs_open_purchase_orders` and `totvs_open_production_orders`.
- Operational defaults in startup context: price, cost and stock code lists are now exposed via `operationalDefaults`.

### Changed
- `daily_dashboard` now uses the receivable documents endpoint and returns partial section errors instead of failing the whole dashboard.
- Product and stock aggregators now read price/cost/stock defaults from startup context, with `.env` fallback.
- Purchase order open statuses `[1,3,5]` documented as the standard TOTVS default.

### Tests
- Test suite expanded to 128 tests.

## [3.1.2] — 2026-04-27

### Adicionado
- `totvs_get_instructions` — guia completo do servidor para LLMs: tools por categoria, fluxo de status, dicas de uso. Resolve o problema de LLMs tentando criar scripts Python em vez de usar as tools MCP.
- Variável de ambiente `TOTVS_OPERATION_CONTEXT`: permite injetar contexto operacional da empresa (ex: significado real dos status de pedido) no guia retornado pela tool.

## [3.1.1] — 2026-04-26

### Corrigido
- `context_cache`: branches agora usa default `1` quando `TOTVS_BRANCH_CODES` não está configurado.
- `context_cache._load_operations`: adicionados params de data obrigatórios; corrigido mapeamento de campos (`operationCode`/`description`).
- `context_cache._discover_price_types`: corrigido formato do body — API exige `option.prices[{branchCode, priceCodeList}]`.
- `context_cache._discover_cost_types`: corrigido formato do body — API exige `option.costs[{branchCode, costCodeList}]` + `filter.hasCost`/`branchCostCodeList`.
- `search_costs`: corrigido body — agora usa `option.costs` e `filter.hasCost`/`branchCostCodeList` conforme exigido pela API.

### Documentação
- README reescrito com documentação técnica completa: tabela de tools por módulo, estrutura do projeto, variáveis de ambiente, exemplos de uso.

## [3.1.0] — 2026-04-25

### Corrigido
- `update_product_data` estava com bug crítico: usava POST quando devia ser PUT, e endpoint errado. Tool nunca funcionou. Refatorada com auto-roteamento (simples vs batch).
- `update_product_price` exigia `valueType` mas não documentava no schema. Adicionado fallback pra Price quando omitido. Aliases P/C aceitos.

### Adicionado
- `tools/_value_types.py` — normalização de Price/Cost com aliases P/C.
- `update_product_price_only` — atualiza preço com valueType='Price' injetado.
- `update_product_cost` — atualiza custo com valueType='Cost' injetado.
- `update_product_simple` — alias claro pro PUT /products/{code}/{branchCode}.
- `update_product_branch_info_batch` — update em lote por filial.
- Schema enriquecido de `update_product_data` (weight, ncmCode, CST, flags).
- Schema enriquecido de `search_prices` (filter.change, option.prices, digitalPromotionPrices).

### Mudado
- `context_cache.py` agora descobre `priceTypes` e `costTypes` reais via top 20 produtos vendidos. Antes vinha vazio.
- `get_context` ganhou parâmetro `verbose` (default false). Slim mode retorna ~5KB; verbose retorna cache completo.
- Carregamento do cache agora é resiliente: falha em um endpoint não impede os outros.

### Testes
- 26 testes novos. Total do projeto: 117.

## [3.0.0] — 2026-04-24

### Removido
- Módulo Analytics completo (24 tools)
- Variável de ambiente `TOTVS_ENABLE_ANALYTICS` (não tem mais função)

### Razão da remoção
Analytics é módulo opcional do TOTVS Moda — a maioria dos usuários não contrata. Manter no projeto adicionava 24 tools que aparecem no LLM mas retornam 401/403, polui a interface, e gera consumo desnecessário de tokens no system prompt.

Quem precisar de analytics pode contribuir via PR ou manter um fork.

### Migração
Se você tem `TOTVS_ENABLE_ANALYTICS` no seu `.env` ou `mcp.json`, pode remover. Não tem mais efeito.

Nenhuma outra mudança. Tools dos demais 15 módulos continuam idênticas.

### Documentação adicionada
- Technical docs for project patterns and setup
- `docs/PATTERNS.md` — padrões obrigatórios

---

## [2.1.6] - 2026-04-20

### Fixed

#### Critical Bug Fix: ProductTools.search_products

- **`tools/product.py`**: Fixed `search_products` request body structure
  - Was sending all parameters directly in `filter` object
  - API requires `option.BranchInfoCode` (mandatory field)
  - When using `priceCodeList`, must also set `filter.hasPrice = true`
  - When using `priceCodeList`, must populate `filter.priceCodeList` and `filter.branchPriceCodeList`
  - Previous implementation returned HTTP 400 errors
  - Now correctly structures request with both `option` and `filter` objects
  - Validated with manual testing: successfully retrieves products from production API

**Impact**: `totvs_search_products` tool is now fully functional

### Changed

- Updated `.gitignore` to exclude test files (test_manual.py, test_phase2.py, TEST_RESULTS.md, TESTING_ROADMAP.md)

## [2.1.5] - 2026-04-18

### Added - 15 New Endpoints

#### Sales Order - Complete Item Management (10 endpoints)

- **`totvs_add_order_items`**: Add items to existing order (POST `/sales-order/v2/items`)
- **`totvs_remove_order_item`**: Remove item from order (DELETE `/sales-order/v2/items`)
- **`totvs_cancel_order_items`**: Cancel item quantities (POST `/sales-order/v2/cancel-items`)
- **`totvs_change_order_item_quantity`**: Change item quantities (POST `/sales-order/v2/quantity-items`)
- **`totvs_update_order_items_additional`**: Update item additional data (POST `/sales-order/v2/additional-items`)
- **`totvs_add_order_observation`**: Add observation to order (POST `/sales-order/v2/observations-order`)
- **`totvs_update_order_shipping`**: Update shipping/freight data (POST `/sales-order/v2/shipping-order`)
- **`totvs_update_order_additional`**: Update tracking, ecommerce, omni data (POST `/sales-order/v2/additional-order`)
- **`totvs_search_batch_items`**: Search order batches by status and change date (GET `/sales-order/v2/batch-items`)
- **`totvs_create_order_relationship_counts`**: Link counts to order (POST `/sales-order/v2/relationship-counts`)

Sales Order module upgraded from "consultation only" to **full operational management** - add/remove items, adjust quantities, update observations, freight, and tracking via natural language.

#### Product - Missing Write Operations (3 endpoints)

- **`totvs_create_reference`**: Create new product reference (POST `/product/v2/references`)
- **`totvs_update_barcode`**: Update existing barcode (POST `/product/v2/barcodes/update`)
- **`totvs_create_classification_type`**: Create classification type (POST `/product/v2/classifications`)

#### Accounts Receivable - Module Completed (2 endpoints)

- **`totvs_move_gift_check`**: Move gift check (POST `/accounts-receivable/v2/gift-check-movements`)
- **`totvs_upsert_invoice_commission`**: Create/update invoice commission (POST `/accounts-receivable/v2/comission`)

**Accounts Receivable module now covers 100% of official swagger endpoints.**

### Testing

- Added 21 new contract tests covering all 15 new endpoints
- Validates HTTP method, URL, required fields, and body shape
- Total test suite: **57 tests passing** (16 client + 20 regression + 21 new)
- Test execution time: ~0.5s

### Project Stats

- **75+ tools** across 18 modules
- **Accounts Receivable**: 100% swagger coverage
- **Account Payable**: 100% swagger coverage
- **Sales Order**: Full operational management capabilities

## [2.2.0] - 2026-04-18

### Added

#### Testing Infrastructure

- **Automated Testing Suite**: Added 36 comprehensive tests
  - `tests/test_totvs_client.py`: 16 tests covering HTTP client, OAuth2, retry logic, and error handling
  - `tests/test_tools_regressions.py`: 20 regression tests ensuring all 5 critical bug fixes remain fixed
  - `tests/conftest.py`: Shared pytest fixtures with respx mocking
  - `pytest.ini`: pytest configuration with async support

- **Continuous Integration**: GitHub Actions workflow
  - `.github/workflows/tests.yml`: Automated tests on Python 3.11 and 3.12
  - Runs on every push and pull request
  - Completes in under 1 minute

- **Contributing Guide**: `CONTRIBUTING.md`
  - Guidelines for opening pull requests
  - Instructions for running tests locally
  - Code style and quality requirements

### Testing Coverage

- ✅ OAuth2 token acquisition and auto-refresh
- ✅ HTTP retry logic with exponential backoff
- ✅ Error handling and parsing
- ✅ All 5 critical bug fixes from v2.0.1:
  - `update_product_data` uses PUT (not POST)
  - IMAGE endpoints use correct swagger paths
  - `search_voucher` uses GET (not POST)
  - `change_order_status` uses correct payload
  - `change_charge_type` validation works

## [2.0.1] - 2026-04-18

### Fixed

#### Critical Bug Fixes

- **`tools/product.py`**: Fixed `update_product_data` HTTP method from POST to PUT
  - Was returning HTTP 405 (Method Not Allowed) in production
  - Swagger specifies PUT `/api/totvsmoda/product/v2/data`

- **`tools/image.py`**: Complete rewrite with correct swagger endpoints
  - Previous code used `/product-images` which doesn't exist
  - All 3 image tools were returning HTTP 404
  - Now implements 6 correct methods:
    - `search_product_images` - POST `/product/search`
    - `upload_product_image` - POST `/product`
    - `import_image_no_link` - POST `/V2/imports`
    - `upload_person_image` - POST `/persons`
    - `list_person_images` - GET `/persons`
    - `get_person_image_base64` - GET `/person-images`

- **`tools/voucher.py`**: Fixed `search_voucher` HTTP method
  - Changed from POST with body to GET with query params
  - Was returning HTTP 404
  - Removed orphan `get_voucher` method (endpoint doesn't exist in swagger)

- **`tools/sales_order.py`**: Fixed `change_order_status` payload schema
  - Changed field from `newStatus` to `statusOrder`
  - Now enforces valid enum values:
    - `InProgress`, `BillingReleased`, `Blocked`, `InComposition`, `InAnalysis`
  - Was being rejected with HTTP 400 Bad Request
  - Added backward compatibility for `newStatus`
  - Added optional fields: `reasonBlockingCode`, `reasonBlockingDescription`

- **`tools/sales_order.py`**: Enhanced `cancel_order`
  - Added optional `ReasonCancellationDescription` field (max 80 chars)

- **`tools/accounts_receivable.py`**: Fixed `change_charge_type` validation
  - Added validation to ensure `customerCode` OR `customerCpfCnpj` is provided
  - Both fields marked as required in swagger but are mutually exclusive

#### Server Improvements

- **`server.py`**: Fixed ROUTING type hints
  - Removed `"totvs_get_context": None` breaking `dict[str, tuple[str, str]]`
  - Removed orphan `"totvs_get_price_tables_headers"` entry
  - Updated all 6 IMAGE tool mappings to new method names

### Added

- **`server.py`**: Added missing `totvs_search_seller_pending_conditionals` tool
  - Method existed in `tools/analytics.py` but was orphan
  - Now properly registered in TOOLS and ROUTING

## [2.0.0] - 2026-04-16

- Initial release with 16 modules and 135+ tools
