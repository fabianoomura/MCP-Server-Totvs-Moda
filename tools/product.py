"""
Product Tools
=============
TOTVS Moda Product API V2 — /api/totvsmoda/product/v2/

v2.3.0 additions (3 new endpoints):
- create_reference: POST /references
- update_barcode: POST /barcodes/update
- create_classification_type: POST /classifications (not to be confused with GET)
"""
import logging
from typing import Any
from totvs_client import TotvsApiError, TotvsClient
from tools._fields import apply_fields
from tools._defaults import inject_branch_defaults
import response_cache as cache
from tools._value_types import normalize_value_type

logger = logging.getLogger("totvs-moda-mcp.product")
BASE = "/api/totvsmoda/product/v2"


def _pascal_params(args: dict[str, Any]) -> dict[str, Any]:
    return {k[:1].upper() + k[1:]: v for k, v in args.items() if v is not None and k != "fields"}


class ProductTools:
    def __init__(self, client: TotvsClient) -> None:
        self.client = client

    def _invalidate_after_write(self) -> None:
        for prefix in (
            "balances",
            "stock",
            "product360_full",
            "stock_by_kind",
            "open_production_orders",
        ):
            cache.invalidate(prefix)

    # ── READ ──────────────────────────────────────────────────────────────

    async def search_products(self, args: dict[str, Any]) -> Any:
        """POST /products/search."""
        args = inject_branch_defaults(args)
        # Business filter fields per CLAUDE.md ProductFilterModel
        filter_fields = {
            "productCodeList", "referenceCodeList", "productName", "groupCodeList",
            "startProductCode", "endProductCode", "classifications", "branchInfo",
            "hasPrice", "branchPriceCodeList", "priceCodeList", "hasCost",
            "branchCostCodeList", "costCodeList", "hasPriceTableItem",
            "branchPriceTableCodeList", "priceTableCodeList", "hasStock",
            "branchStockCode", "stockCode", "hasWebInfo", "change",
            "suppliers", "manufacturers",
        }

        # Build filter object
        flt: dict[str, Any] = {k: v for k, v in args.items() if k in filter_fields and v is not None}

        # Build option object - BranchInfoCode is required
        option: dict[str, Any] = dict(args.get("option") or {})
        if args.get("branchCodeList") and not option:
            option["branchInfoCode"] = args["branchCodeList"][0] if isinstance(args["branchCodeList"], list) else args["branchCodeList"]

        # If priceCodeList provided in args, set hasPrice and copy to filter
        if args.get("priceCodeList"):
            flt["hasPrice"] = True
            if "priceCodeList" not in flt:
                flt["priceCodeList"] = args["priceCodeList"]
            # branchPriceCodeList defaults to branchCodeList if not specified
            if "branchPriceCodeList" not in flt and args.get("branchCodeList"):
                flt["branchPriceCodeList"] = args["branchCodeList"]

        # Build body
        body: dict[str, Any] = {"page": args.get("page", 1), "pageSize": args.get("pageSize", 100)}

        if option:
            body["option"] = option
        if flt:
            body["filter"] = flt
        if args.get("expand"):
            body["expand"] = args["expand"]
        if args.get("order"):
            body["order"] = args["order"]

        result = await self.client.post(f"{BASE}/products/search", body)
        return apply_fields(result, args)

    async def get_product(self, args: dict[str, Any]) -> Any:
        """GET /products/{code}/{branchCode}."""
        args = inject_branch_defaults(args)
        code = args["code"]
        branch = args.get("branchCode", 1)
        return await self.client.get(f"{BASE}/products/{code}/{branch}")

    async def search_product_codes(self, args: dict[str, Any]) -> Any:
        """POST /product-codes/search."""
        flt = {k: v for k, v in args.items() if k not in ("page", "pageSize", "order", "fields") and v is not None}
        body: dict[str, Any] = {"filter": flt, "page": args.get("page", 1), "pageSize": args.get("pageSize", 100)}
        if args.get("order"):
            body["order"] = args["order"]
        result = await self.client.post(f"{BASE}/product-codes/search", body)
        return apply_fields(result, args)

    async def search_balances(self, args: dict[str, Any]) -> Any:
        """POST /balances/search — Saldos de estoque por filtro geral.
        option.balances[{branchCode, stockCodeList}] é obrigatório."""
        args = inject_branch_defaults(args)
        filter_keys = {"productCodeList", "referenceCodeList", "productName", "groupCodeList",
                       "startProductCode", "endProductCode", "classifications", "branchInfo",
                       "hasStock", "change", "suppliers", "manufacturers",
                       "hasPrice", "branchPriceCodeList", "priceCodeList",
                       "hasCost", "branchCostCodeList", "costCodeList",
                       "hasPriceTableItem", "branchPriceTableCodeList",
                       "priceTableCodeList", "hasWebInfo"}
        flt = {k: v for k, v in args.items() if k in filter_keys and v is not None}
        if args.get("option"):
            option = args["option"]
        else:
            balance_option: dict[str, Any] = {
                "branchCode": args.get("branchCode", 1),
                "stockCodeList": args.get("stockCodeList", [1]),
            }
            for field in (
                "isSalesOrder", "salesOrderStatusList", "isTransaction",
                "isProductionPlanning", "isPurchaseOrder", "isProductionOrder",
                "cycleProductionPlanningCodeList",
            ):
                if args.get(field) is not None:
                    balance_option[field] = args[field]
            option = {"balances": [balance_option]}
        body: dict[str, Any] = {
            "filter": flt,
            "option": option,
            "page": args.get("page", 1),
            "pageSize": args.get("pageSize", 1000),
        }
        if args.get("order"):
            body["order"] = args["order"]
        if args.get("expand"):
            body["expand"] = args["expand"]
        cached = cache.get("balances", body, cache.STOCK)
        if cached is not None:
            return apply_fields(cached, args)

        result = await self.client.post(f"{BASE}/balances/search", body)
        cache.put("balances", body, result)
        return apply_fields(result, args)

    async def search_prices(self, args: dict[str, Any]) -> Any:
        """POST /prices/search."""
        args = inject_branch_defaults(args)
        filter_fields = {"productCodeList", "referenceCodeList", "priceTableCodeList"}
        price_codes = args.get("priceCodeList")
        if not price_codes:
            raise ValueError("priceCodeList é obrigatório.")
        prices_option = {
            "branchCode": args.get("branchCode"),
            "priceCodeList": [int(c) for c in price_codes],
            "page": args.get("page", 1),
            "pageSize": args.get("pageSize", 100),
        }
        prices_option = {k: v for k, v in prices_option.items() if v is not None}
        body = {
            "filter": {k: v for k, v in args.items() if k in filter_fields and v is not None},
            "option": {"prices": [prices_option]},
        }
        result = await self.client.post(f"{BASE}/prices/search", body)
        return apply_fields(result, args)

    async def search_price_tables(self, args: dict[str, Any]) -> Any:
        """POST /price-tables/search."""
        args = inject_branch_defaults(args)
        filter_fields = {
            "productCodeList", "referenceCodeList", "productName", "groupCodeList",
            "startProductCode", "endProductCode", "classifications", "change",
            "branchInfo", "suppliers", "manufacturers", "hasPrice",
            "branchPriceCodeList", "priceCodeList", "hasCost",
            "branchCostCodeList", "costCodeList", "hasPriceTableItem",
            "branchPriceTableCodeList", "priceTableCodeList", "hasStock",
            "branchStockCode", "stockCode", "hasWebInfo",
        }
        branch_codes = args.get("branchCodeList") or ([args["branchCode"]] if args.get("branchCode") else None)
        if not branch_codes:
            raise ValueError("branchCode ou branchCodeList é obrigatório.")
        price_table_code = args.get("priceTableCode")
        if not price_table_code:
            raise ValueError("priceTableCode é obrigatório.")
        option = args.get("option") or {"branchCodeList": branch_codes, "priceTableCode": int(price_table_code)}
        body: dict[str, Any] = {
            "filter": {k: v for k, v in args.items() if k in filter_fields and v is not None},
            "option": option,
        }
        if args.get("page"):
            body["page"] = args["page"]
        if args.get("pageSize"):
            body["pageSize"] = args["pageSize"]
        if args.get("order"):
            body["order"] = args["order"]
        result = await self.client.post(f"{BASE}/price-tables/search", body)
        return apply_fields(result, args)

    async def get_price_tables_headers(self, args: dict[str, Any]) -> Any:
        """GET /price-tables-headers."""
        args = inject_branch_defaults(args)
        params = {k: v for k, v in args.items() if v is not None}
        return await self.client.get(f"{BASE}/price-tables-headers", params=params or None)

    async def search_costs(self, args: dict[str, Any]) -> Any:
        """POST /costs/search — requer option.costs[{branchCode, costCodeList}]."""
        args = inject_branch_defaults(args)
        branch = args.get("branchCode", 1)
        filter_fields = {"productCodeList", "referenceCodeList", "productName", "groupCodeList"}
        flt: dict[str, Any] = {k: v for k, v in args.items() if k in filter_fields and v is not None}
        cost_codes = args.get("costCodeList")
        if not cost_codes:
            raise ValueError("costCodeList é obrigatório.")
        flt["hasCost"] = True
        flt["branchCostCodeList"] = [branch]
        flt["costCodeList"] = [int(c) for c in cost_codes]
        body: dict[str, Any] = {
            "filter": flt,
            "option": {"costs": [{"branchCode": branch, "costCodeList": [int(c) for c in cost_codes]}]},
            "page": args.get("page", 1),
            "pageSize": args.get("pageSize", 100),
        }
        if args.get("order"):
            body["order"] = args["order"]
        result = await self.client.post(f"{BASE}/costs/search", body)
        return apply_fields(result, args)

    async def search_references(self, args: dict[str, Any]) -> Any:
        """POST /references/search — Consulta referências.

        ReferenceInDto exige `filter` e `option` como campos irmãos no topo do
        body (option.branchInfoCode é obrigatório); não são a mesma coisa.
        """
        args = inject_branch_defaults(args)
        excluded = ("page", "pageSize", "order", "fields", "option", "expand", "branchCode", "branchCodeList")
        flt = {k: v for k, v in args.items() if k not in excluded and v is not None}

        option: dict[str, Any] = dict(args.get("option") or {})
        if not option:
            branch_list = args.get("branchCodeList")
            option["branchInfoCode"] = branch_list[0] if isinstance(branch_list, list) else args.get("branchCode", 1)

        body: dict[str, Any] = {
            "filter": flt,
            "option": option,
            "page": args.get("page", 1),
            "pageSize": args.get("pageSize", 100),
        }
        if args.get("expand"):
            body["expand"] = args["expand"]
        if args.get("order"):
            body["order"] = args["order"]
        result = await self.client.post(f"{BASE}/references/search", body)
        return apply_fields(result, args)

    async def get_grid(self, args: dict[str, Any]) -> Any:
        """GET /grid."""
        args = inject_branch_defaults(args)
        params = {k: v for k, v in args.items() if v is not None}
        return await self.client.get(f"{BASE}/grid", params=params or None)

    async def get_category(self, args: dict[str, Any]) -> Any:
        """GET /category."""
        args = inject_branch_defaults(args)
        params = {k: v for k, v in args.items() if v is not None}
        return await self.client.get(f"{BASE}/category", params=params or None)

    async def search_colors(self, args: dict[str, Any]) -> Any:
        """POST /colors/search."""
        args = inject_branch_defaults(args)
        flt = {k: v for k, v in args.items() if k not in ("page", "pageSize", "order", "fields") and v is not None}
        body: dict[str, Any] = {"filter": flt, "page": args.get("page", 1), "pageSize": args.get("pageSize", 100)}
        if args.get("order"):
            body["order"] = args["order"]
        result = await self.client.post(f"{BASE}/colors/search", body)
        return apply_fields(result, args)

    async def get_classifications(self, args: dict[str, Any]) -> Any:
        """GET /classifications — Consulta classificações (método GET)."""
        params = {k: v for k, v in args.items() if v is not None}
        return await self.client.get(f"{BASE}/classifications", params=params or None)

    async def search_batch(self, args: dict[str, Any]) -> Any:
        """POST /batch/search."""
        args = inject_branch_defaults(args)
        flt = {k: v for k, v in args.items() if k not in ("page", "pageSize", "order", "fields") and v is not None}
        body: dict[str, Any] = {"filter": flt, "page": args.get("page", 1), "pageSize": args.get("pageSize", 100)}
        if args.get("order"):
            body["order"] = args["order"]
        result = await self.client.post(f"{BASE}/batch/search", body)
        return apply_fields(result, args)

    async def get_measurement_units(self, args: dict[str, Any]) -> Any:
        """GET /measurement-unit."""
        return await self.client.get(f"{BASE}/measurement-unit")

    async def get_additional_field_types(self, args: dict[str, Any]) -> Any:
        """GET /additional-fields-types."""
        result = await self.client.get(f"{BASE}/additional-fields-types", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    async def get_classification_types(self, args: dict[str, Any]) -> Any:
        """GET /classificationType."""
        result = await self.client.get(f"{BASE}/classificationType", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    async def get_product_grouper_configurations(self, args: dict[str, Any]) -> Any:
        """GET /product-grouper-configuration."""
        result = await self.client.get(f"{BASE}/product-grouper-configuration", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    async def get_instruction_items(self, args: dict[str, Any]) -> Any:
        """GET /instruction-items."""
        result = await self.client.get(f"{BASE}/instruction-items", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    async def get_price_table_scales(self, args: dict[str, Any]) -> Any:
        """GET /price-table-scales."""
        result = await self.client.get(f"{BASE}/price-table-scales", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    async def get_composition_group_product(self, args: dict[str, Any]) -> Any:
        """GET /composition-group-product."""
        self._require_composition_filter(args)
        result = await self.client.get(f"{BASE}/composition-group-product", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    async def get_composition_product(self, args: dict[str, Any]) -> Any:
        """GET /composition-product."""
        self._require_composition_filter(args)
        result = await self.client.get(f"{BASE}/composition-product", params=_pascal_params(args) or None)
        return apply_fields(result, args)

    @staticmethod
    def _require_composition_filter(args: dict[str, Any]) -> None:
        if not any(args.get(k) for k in ("productCodeList", "groupCodeList", "referenceCodeList")):
            raise ValueError("Informe productCodeList, groupCodeList ou referenceCodeList.")

    async def get_kardex_movement(self, args: dict[str, Any]) -> Any:
        """GET /kardex-movement. `BalanceType` é obrigatório na API (sem ele: 400 'Empty field
        BalanceType'); padrão 1 = FÍSICO, o mesmo stockCode das consultas de saldo."""
        args = inject_branch_defaults(args)
        params = {k: v for k, v in args.items() if v is not None}
        params.setdefault("balanceType", 1)
        return await self.client.get(f"{BASE}/kardex-movement", params=params or None)

    async def search_compositions(self, args: dict[str, Any]) -> Any:
        """POST /compositions."""
        args = inject_branch_defaults(args)
        body = {
            k: v for k, v in args.items()
            if k not in ("branchCode", "branchCodeList", "fields") and v is not None
        }
        body.setdefault("page", 1)
        body.setdefault("pageSize", 100)
        if args.get("order"):
            body["order"] = args["order"]
        if args.get("expand"):
            body["expand"] = args["expand"]
        result = await self.client.post(f"{BASE}/compositions", body)
        return apply_fields(result, args)

    async def search_omni_changed_balances(self, args: dict[str, Any]) -> Any:
        """POST /omni-changed-balances."""
        args = inject_branch_defaults(args)
        flt = {k: v for k, v in args.items() if k not in ("page", "pageSize", "order") and v is not None}
        body: dict[str, Any] = {"filter": flt, "page": args.get("page", 1), "pageSize": args.get("pageSize", 100)}
        if args.get("order"):
            body["order"] = args["order"]
        return await self.client.post(f"{BASE}/omni-changed-balances", body)

    # ── WRITE ─────────────────────────────────────────────────────────────

    async def update_product_price(self, args: dict[str, Any]) -> Any:
        """⚠️ DEPRECATED em v3.1 — use update_product_price_only ou update_product_cost.

        Mantida por retrocompatibilidade. Detecta valueType e delega.
        Aceita aliases 'P'/'C' como atalhos de 'Price'/'Cost'.
        Sem valueType, assume 'Price' (default histórico).
        """
        args = dict(args)
        vt = normalize_value_type(args.get("valueType"))
        if vt == "Cost":
            return await self.update_product_cost(args)
        return await self.update_product_price_only(args)

    async def update_product_price_only(self, args: dict[str, Any]) -> Any:
        """POST /values/update — ⚠️ Atualiza PREÇO DE VENDA. valueType='Price' injetado.

        Faz upsert: tenta UPDATE; se NotFound, faz CREATE.
        """
        result = await self._upsert_product_value(args, value_type="Price")
        self._invalidate_after_write()
        return result

    async def update_product_cost(self, args: dict[str, Any]) -> Any:
        """POST /values/update — ⚠️ Atualiza CUSTO. valueType='Cost' injetado.

        Faz upsert: tenta UPDATE; se NotFound, faz CREATE.
        """
        result = await self._upsert_product_value(args, value_type="Cost")
        self._invalidate_after_write()
        return result

    async def _upsert_product_value(self, args: dict[str, Any], value_type: str) -> Any:
        """Helper interno para upsert de Price ou Cost.

        Força valueType ao tipo passado (sobrescreve qualquer coisa que vier).
        """
        args = inject_branch_defaults(args)
        branch = args.get("branchCode")

        if args.get("products"):
            products = args["products"]
            for p in products:
                for v in p.get("values", []):
                    v["valueType"] = value_type
                    if "branchCode" not in v and branch is not None:
                        v["branchCode"] = branch
        else:
            if not all(k in args for k in ("productCode", "valueCode", "value")):
                raise ValueError(
                    "Modo simples requer productCode, valueCode e value. "
                    "Para lote use products=[{productCode, values:[...]}]"
                )
            products = [{
                "productCode": args["productCode"],
                "values": [{
                    "branchCode": branch,
                    "valueType": value_type,
                    "valueCode": args["valueCode"],
                    "value": args["value"],
                }]
            }]

        body = {"products": products}
        return await self.client.upsert(
            update_path=f"{BASE}/values/update",
            create_path=f"{BASE}/values/create",
            body=body,
        )

    async def search_promotions(self, args: dict[str, Any]) -> Any:
        """GET /promotion — Consulta promoções (PRDFM002) por filial/código/status/período."""
        args = inject_branch_defaults(args)
        if args.get("branchCode") is None and args.get("branchCodeList"):
            args["branchCode"] = args["branchCodeList"][0]
        query = {k: v for k, v in args.items()
                 if k not in ("fields", "branchCodeList") and v is not None}
        params = _pascal_params(query)
        result = await self.client.get(f"{BASE}/promotion", params=params or None)
        return apply_fields(result, args)

    async def update_promotion_price(self, args: dict[str, Any]) -> Any:
        """POST /promotion-values/update — ⚠️ Altera o valor de promoção (PRDFM002).

        Contrato real: {branchCode, promotionCode, items:[{productCode, promotionValue}]}.
        - Modo simples: branchCode + promotionCode + productCode + promotionValue
        - Modo lote: branchCode + promotionCode + items[]
        Aceita `promotionPrice` como alias de `promotionValue` (compat).
        """
        args = inject_branch_defaults(args)
        branch = args.get("branchCode")
        if branch is None and args.get("branchCodeList"):
            branch = args["branchCodeList"][0]
        items = args.get("items")
        if not items and args.get("productCode") is not None:
            value = args.get("promotionValue")
            if value is None:
                value = args.get("promotionPrice")
            items = [{"productCode": args["productCode"], "promotionValue": value}]
        body = {
            "branchCode": branch,
            "promotionCode": args.get("promotionCode"),
            "items": items or [],
        }
        result = await self.client.post(f"{BASE}/promotion-values/update", body)
        self._invalidate_after_write()
        return result

    async def update_product_data(self, args: dict[str, Any]) -> Any:
        """⚠️ Atualiza dados de produto (peso, NCM, CST, etc).

        Auto-roteamento:
        - Se passar productCode (singular) → PUT /products/{code}/{branchCode} (simples)
        - Se passar productCodeList ou outros filtros → PUT /data (lote)

        Endpoint simples valida em produção pela MOOUI (alterar_peso.py).
        """
        args = inject_branch_defaults(args)

        # Modo simples
        if args.get("productCode") and not args.get("productCodeList"):
            code = args["productCode"]
            branch = args["branchCode"]
            excluded = {"productCode", "branchCode", "productCodeList",
                       "barCodeList", "groupCode", "referenceCode"}
            body = {k: v for k, v in args.items()
                    if k not in excluded and v is not None}
            result = await self.client.put(f"{BASE}/products/{code}/{branch}", body)
            self._invalidate_after_write()
            return result

        # Modo batch
        filter_keys = {"productCodeList", "barCodeList",
                       "groupCode", "referenceCode"}
        flt = {}
        payload = {}
        for k, v in args.items():
            if v is None:
                continue
            if k == "branchCode":
                continue
            if k in filter_keys:
                flt[k] = v
            else:
                payload[k] = v

        if not flt:
            raise ValueError(
                "Modo batch requer pelo menos um filtro: "
                "productCodeList, barCodeList, groupCode ou referenceCode."
            )

        body = {"filter": flt, **payload}
        result = await self.client.put(f"{BASE}/data", body)
        self._invalidate_after_write()
        return result

    async def update_product_simple(self, args: dict[str, Any]) -> Any:
        """PUT /products/{code}/{branchCode} — ⚠️ Update unitário simples.

        Endpoint validado pela MOOUI em produção.
        """
        args = inject_branch_defaults(args)
        if not args.get("productCode"):
            raise ValueError("update_product_simple requer productCode.")

        code = args["productCode"]
        branch = args["branchCode"]
        excluded = {"productCode", "branchCode", "productCodeList"}
        body = {k: v for k, v in args.items()
                if k not in excluded and v is not None}

        result = await self.client.put(f"{BASE}/products/{code}/{branch}", body)
        self._invalidate_after_write()
        return result

    async def update_product_branch_info_batch(self, args: dict[str, Any]) -> Any:
        """PUT /branch-info/{branchCode} — ⚠️ Atualização em lote por filial."""
        args = inject_branch_defaults(args)
        branch = args["branchCode"]

        filter_keys = {"productCodeList", "barCodeList",
                       "groupCode", "referenceCode"}
        flt = {}
        payload = {}
        for k, v in args.items():
            if v is None:
                continue
            if k in ("branchCode",):
                continue
            if k in filter_keys:
                flt[k] = v
            else:
                payload[k] = v

        if not flt:
            raise ValueError(
                "update_product_branch_info_batch requer pelo menos um "
                "filtro: productCodeList, barCodeList, groupCode ou referenceCode."
            )

        body = {"filter": flt, **payload}
        result = await self.client.put(f"{BASE}/branch-info/{branch}", body)
        self._invalidate_after_write()
        return result

    async def create_barcode(self, args: dict[str, Any]) -> Any:
        """POST /barcodes — ⚠️ Inclui código de barras."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/barcodes", body)
        self._invalidate_after_write()
        return result

    async def update_barcode(self, args: dict[str, Any]) -> Any:
        """POST /barcodes/update — ⚠️ Altera código de barras existente. NEW in v2.3."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/barcodes/update", body)
        self._invalidate_after_write()
        return result

    async def create_batch(self, args: dict[str, Any]) -> Any:
        """POST /batch/create — ⚠️ Inclui lote e item de lote."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/batch/create", body)
        self._invalidate_after_write()
        return result

    async def update_batch_info(self, args: dict[str, Any]) -> Any:
        """PUT /batch-info - altera dados de item de lote."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.put(f"{BASE}/batch-info", body)
        self._invalidate_after_write()
        return result

    async def create_batch_preferential_sales_order(self, args: dict[str, Any]) -> Any:
        """POST /batch-preferentialsalesorder - vincula item de lote a pedido preferencial."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/batch-preferentialsalesorder", body)
        self._invalidate_after_write()
        return result

    async def upsert_color(self, args: dict[str, Any]) -> Any:
        """POST /colors - inclui ou altera cor."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/colors", body)
        self._invalidate_after_write()
        return result

    async def create_grid(self, args: dict[str, Any]) -> Any:
        """POST /grids - inclui grade."""
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/grids", body)
        self._invalidate_after_write()
        return result

    async def create_reference(self, args: dict[str, Any]) -> Any:
        """POST /references — ⚠️ Inclui nova referência de produto (InsertReferenceCommand).

        Contrato real: referenceSettingsCode, gridCode, groups[], branchs[], skus[]
        são obrigatórios no nível raiz. referenceSettingsCode ("código da máscara",
        campo "Código nível" do PRDFM236) só existe na tela de cadastro do TOTVS
        desktop — não há endpoint de leitura que devolva esse valor.
        """
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/references", body)
        self._invalidate_after_write()
        return result

    async def create_classification_type(self, args: dict[str, Any]) -> Any:
        """POST /classifications — ⚠️ Cria tipo de classificação de produto. NEW in v2.3.

        Não confundir com GET /classifications (consulta). Este POST é para
        criar um novo TIPO de classificação (agrupador), não vincular produtos.
        """
        body = {k: v for k, v in args.items() if v is not None}
        result = await self.client.post(f"{BASE}/classifications", body)
        self._invalidate_after_write()
        return result

    async def create_classification_relationship(self, args: dict[str, Any]) -> Any:
        """POST /classification-relationship/create — ⚠️ Vincula classificações a produtos.
        Fallback automático para UPDATE se AlreadyExist."""
        type_code  = args["typeCode"]
        class_code = str(args["classificationCode"])
        ref_id     = args.get("referenceId", 0)

        def build_products(codes: list) -> list:
            return [
                {"productCode": int(pc), "referenceId": ref_id,
                 "classifications": [{"typeCode": type_code, "code": class_code}]}
                for pc in codes
            ]

        all_codes = list(args["productCodeList"])

        try:
            result = await self.client.post(
                f"{BASE}/classification-relationship/create",
                {"products": build_products(all_codes)},
            )
            self._invalidate_after_write()
            return result
        except TotvsApiError as create_err:
            if not create_err.has_code("AlreadyExist"):
                raise

            err_str = str(create_err)
            import re
            already_codes = set(
                int(m) for m in re.findall(r"ProductCode (\d+) TypeCode \d+ already exist", err_str)
            )
            if not already_codes:
                result = await self.client.post(
                    f"{BASE}/classification-relationship/update",
                    {"products": build_products(all_codes)},
                )
                self._invalidate_after_write()
                return {
                    "operation": "updated",
                    "result": result,
                    "summary": {"total": len(all_codes), "created": 0, "updated": len(all_codes)},
                }

            new_codes = [c for c in all_codes if int(c) not in already_codes]

            results: dict[str, Any] = {}
            if new_codes:
                results["created"] = await self.client.post(
                    f"{BASE}/classification-relationship/create",
                    {"products": build_products(new_codes)},
                )

            if already_codes:
                results["updated"] = await self.client.post(
                    f"{BASE}/classification-relationship/update",
                    {"products": build_products(list(already_codes))},
                )

            results["summary"] = {
                "total": len(all_codes),
                "created": len(new_codes),
                "updated": len(already_codes),
            }
            self._invalidate_after_write()
            return results

    async def create_product_value(self, args: dict[str, Any]) -> Any:
        """POST /values/create — ⚠️ Inclui preço/custo novo."""
        args = inject_branch_defaults(args)
        value_item: dict[str, Any] = {
            "branchCode": args["branchCode"],
            "valueCode": args["valueCode"],
            "value": args["value"],
        }
        if args.get("valueType") is not None:
            value_item["valueType"] = args["valueType"]
        body = {"products": [{"productCode": args["productCode"], "values": [value_item]}]}
        result = await self.client.post(f"{BASE}/values/create", body)
        self._invalidate_after_write()
        return result


# ------------------------------------------------------------------------
# Tool definitions (schemas) — imported by server.py
# ------------------------------------------------------------------------

import mcp.types as types

WRITE_TOOL_ANNOTATIONS: dict[str, bool] = {
    "destructiveHint": True,
    "idempotentHint": False,
    "readOnlyHint": False,
    "openWorldHint": True,
}

TOOLS: list[types.Tool] = [
    types.Tool(
        name="totvs_search_products",
        description=(
            "Busca produtos por filtro. NÃO retorna preço/saldo; use tools específicas. Suporta branchInfo para produto acabado/matéria-prima e expand para dados cadastrais ricos."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "productName": {
                    "type": "string"
                },
                "groupCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "startProductCode": {
                    "type": "integer"
                },
                "endProductCode": {
                    "type": "integer"
                },
                "change": {
                    "type": "object",
                    "description": "ProductChangeFilterModel. Opções inProduct/inBranchInfo/inPrice/inCost/inStock etc funcionam como OU; demais filtros como E."
                },
                "branchInfo": {
                    "type": "object",
                    "description": "{branchCode,isActive,isFinishedProduct,isRawMaterial,isBulkMaterial,isOwnProduction}"
                },
                "classifications": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    },
                    "description": "[{type, codeList}]"
                },
                "suppliers": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    },
                    "description": "[{code, originalCode}]"
                },
                "manufacturers": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    },
                    "description": "[{code}]"
                },
                "hasPrice": {
                    "type": "boolean"
                },
                "branchPriceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "priceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "hasCost": {
                    "type": "boolean"
                },
                "branchCostCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "costCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "hasStock": {
                    "type": "boolean"
                },
                "branchStockCode": {
                    "type": "integer"
                },
                "stockCode": {
                    "type": "integer"
                },
                "hasWebInfo": {
                    "type": "boolean"
                },
                "option": {
                    "type": "object",
                    "description": "ReferenceOptionModel. Default usa branchInfoCode da filial."
                },
                "expand": {
                    "type": "string",
                    "description": "barCodes,classifications,additionalFields,suppliers,manufacturers,additionalColorInformation,referenceCategories,referenceCodeSequences,webData,details,branchesProductBlocked,conservationInstructions"
                },
                "order": {
                    "type": "string",
                    "description": "productSku,referenceCode,colorCode,productSize,productCode,maxChangeFilterDate"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 1000,
                    "description": "Máximo 1000 no Swagger"
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product",
        description="Dados completos de um produto/pack pelo código.",
        inputSchema={
            "type": "object",
            "properties": {
                "code": {
                    "type": "integer"
                },
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                }
            },
            "required": [
                "code"
            ]
        },
    ),
    types.Tool(
        name="totvs_search_product_balances",
        description=(
            "Consulta saldos de estoque. Retorna items[] com: productCode, name, productSku, branchCode, balance (quantidade disponível), reservedBalance. Aceita filter.branchCodeList, filter.productCodeList, filter.referenceCodeList. Para alertas de estoque baixo (< threshold) use totvs_low_stock_alert. Use fields=['productCode','balance'] se quiser apenas quantidades."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial (padrão 1)"
                },
                "stockCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "description": "Tipos de saldo (padrão [1])"
                },
                "isSalesOrder": {
                    "type": "boolean",
                    "description": "Incluir saldo reservado em pedidos de venda"
                },
                "salesOrderStatusList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "description": "Status de pedido considerados quando isSalesOrder=true"
                },
                "isTransaction": {
                    "type": "boolean"
                },
                "isProductionPlanning": {
                    "type": "boolean"
                },
                "isPurchaseOrder": {
                    "type": "boolean"
                },
                "isProductionOrder": {
                    "type": "boolean"
                },
                "cycleProductionPlanningCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "branchInfo": {
                    "type": "object",
                    "description": "Filtro por empresa: ativo/acabado/matéria-prima/material consumo"
                },
                "option": {
                    "type": "object",
                    "description": "ProductBalanceOptionModel completo; se informado substitui balances padrão"
                },
                "expand": {
                    "type": "string",
                    "description": "locations"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 1000,
                    "description": "Máximo 1000 no Swagger"
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_search_product_prices",
        description=(
            "Consulta preços de produtos. priceCodeList é OBRIGATÓRIO. Retorna items[] com prices[]={branchCode, priceCode, priceName, price, promotionalPrice, promotionalInformation, informationOtherPromotions}. Para alterar use totvs_update_product_price_only ou totvs_update_product_cost. Use option.prices=[{branchCode, priceCodeList, isPromotionalPrice, isScheduledPrice}] pra incluir blocos de promoção/agenda. Use fields=['productCode','prices.price'] para reduzir tokens."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "priceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "description": "Códigos de tabela (consulte priceTypes em totvs_get_context)"
                },
                "branchCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "change": {
                    "type": "object",
                    "description": "Filtro de alterações no período",
                    "properties": {
                        "startDate": {
                            "type": "string"
                        },
                        "endDate": {
                            "type": "string"
                        },
                        "inProduct": {
                            "type": "boolean"
                        },
                        "inPrice": {
                            "type": "boolean"
                        },
                        "inPromotionalPrice": {
                            "type": "boolean"
                        },
                        "inScheduledPrice": {
                            "type": "boolean"
                        },
                        "inDigitalPromotionPrice": {
                            "type": "boolean"
                        },
                        "branchPriceCodeList": {
                            "type": "array",
                            "items": {
                                "type": "integer"
                            }
                        },
                        "priceCodeList": {
                            "type": "array",
                            "items": {
                                "type": "integer"
                            }
                        }
                    }
                },
                "option": {
                    "type": "object",
                    "description": "Opções de retorno",
                    "properties": {
                        "prices": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "branchCode": {
                                        "type": "integer"
                                    },
                                    "priceCodeList": {
                                        "type": "array",
                                        "items": {
                                            "type": "integer"
                                        }
                                    },
                                    "isPromotionalPrice": {
                                        "type": "boolean"
                                    },
                                    "isScheduledPrice": {
                                        "type": "boolean"
                                    }
                                }
                            }
                        },
                        "digitalPromotionPrices": {
                            "type": "object",
                            "properties": {
                                "branchCodeList": {
                                    "type": "array",
                                    "items": {
                                        "type": "integer"
                                    }
                                },
                                "isInformationOtherDigitalPromotions": {
                                    "type": "boolean"
                                }
                            }
                        }
                    }
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_search_price_tables",
        description="Preços de produtos baseados em tabela de preço. branchCode e priceTableCode são obrigatórios.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial (usado como branchCodeList)"
                },
                "branchCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "description": "Lista de filiais (alternativa a branchCode)"
                },
                "priceTableCode": {
                    "type": "integer",
                    "description": "Código da tabela de preço"
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "productName": {
                    "type": "string"
                },
                "change": {
                    "type": "object"
                },
                "branchInfo": {
                    "type": "object"
                },
                "suppliers": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                },
                "manufacturers": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                },
                "classifications": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {
                                "type": "integer"
                            },
                            "codeList": {
                                "type": "array",
                                "items": {
                                    "type": "string"
                                }
                            }
                        }
                    },
                    "description": "Filtro por classificação: [{type: 11, codeList: ['7']}]"
                },
                "option": {
                    "type": "object",
                    "description": "PriceTableOptionModel completo"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 1000,
                    "description": "Máximo 1000 no Swagger"
                },
                "order": {
                    "type": "string",
                    "description": "productSku,referenceCode,colorCode,productSize,productCode"
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            },
            "required": [
                "priceTableCode"
            ]
        },
    ),
    types.Tool(
        name="totvs_search_product_references",
        description="Referências de produtos com grade, cor e composição. Use fields para reduzir tokens.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "groupCodeList": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Códigos de grupo (último nível da referência)"
                },
                "expand": {
                    "type": "string",
                    "description": "observations,details,barCodes,classifications,additionalFields,composition,suppliers,manufacturers,referenceCodeSequences,webData,webDetail,referenceCategories,measurementTableOmni,branchesProductBlocked,conservationInstructions"
                },
                "order": {
                    "type": "string"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_grid",
        description="Grades (tamanhos) disponíveis no TOTVS.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_search_product_colors",
        description="Cores de produtos. Use fields para reduzir tokens.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "colorCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_search_product_batch",
        description="Lotes de produto. Use fields para reduzir tokens.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_kardex_movement",
        description=("Movimentação kardex (entradas/saídas) de produto — mostra também o que "
                     "sai SEM nota (ajuste de saída, balanço). Intervalo máximo de 180 dias."),
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "productCode": {
                    "type": "integer"
                },
                "startDate": {
                    "type": "string",
                    "description": "Data inicial ISO 8601"
                },
                "endDate": {
                    "type": "string",
                    "description": "Data final ISO 8601 (máx. 180 dias após a inicial)"
                },
                "balanceType": {
                    "type": "integer",
                    "description": "Tipo de saldo (padrão 1 = FÍSICO). A API recusa sem ele "
                                   "('Empty field BalanceType')."
                }
            },
            "required": [
                "branchCode",
                "productCode"
            ]
        },
    ),
    types.Tool(
        name="totvs_search_product_compositions",
        description="Composições de produto por código/fibra. Use expand='fibers'.",
        inputSchema={
            "type": "object",
            "properties": {
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "codeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "fibers": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                },
                "description": {
                    "type": "string"
                },
                "fiberDescription": {
                    "type": "string"
                },
                "expand": {
                    "type": "string",
                    "description": "fibers"
                },
                "order": {
                    "type": "string",
                    "description": "code,maxChangeFilterDate"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_additional_field_types",
        description=(
            "Tipos de campos adicionais de produto. Use para descobrir codigos antes de filtrar ou atualizar dados adicionais."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "codeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "description": {
                    "type": "string"
                },
                "order": {
                    "type": "string",
                    "description": "code,maxChangeFilterDate"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_classification_types",
        description="Tipos de classificacao de produto disponiveis. Use antes de consultar ou gravar classificacoes.",
        inputSchema={
            "type": "object",
            "properties": {
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "classificationTypeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "isGroup": {
                    "type": "boolean"
                },
                "order": {
                    "type": "string",
                    "description": "code,maxChangeFilterDate"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_composition_group_product",
        description=(
            "Composicao por grupo/produto/referencia. Requer productCodeList, groupCodeList ou referenceCodeList."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "groupCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_composition_product",
        description=(
            "Composicao especifica de produto por produto/grupo/referencia. Requer productCodeList, groupCodeList ou referenceCodeList."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "groupCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_instruction_items",
        description="Itens de instrucao de conservacao/manuseio de produto. Suporta expand='image,globalImage'.",
        inputSchema={
            "type": "object",
            "properties": {
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "codeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "grouperCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "description": {
                    "type": "string"
                },
                "expand": {
                    "type": "string",
                    "description": "image,globalImage"
                },
                "order": {
                    "type": "string",
                    "description": "code,maxChangeFilterDate"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_price_table_scales",
        description="Escalas de tabela de preco por codigo de escala/tabela.",
        inputSchema={
            "type": "object",
            "properties": {
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "scaleCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "priceTableCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 1000
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_grouper_configurations",
        description="Configuracoes de agrupador de produto.",
        inputSchema={
            "type": "object",
            "properties": {
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "grouperCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "order": {
                    "type": "string",
                    "description": "grouperCode,maxChangeFilterDate"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_create_product_classification",
        description=(
            "⚠️ ESCRITA — Upsert de classificação de produto. Tenta incluir; se já existir, altera. Em lote misto separa itens novos e existentes quando a API informa ProductCode no erro."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "description": "Lista de códigos de produto"
                },
                "typeCode": {
                    "type": "integer",
                    "description": "Código do tipo de classificação (ex: 11 = web - tipo produto)"
                },
                "classificationCode": {
                    "type": "string",
                    "description": "Código da classificação (ex: '7' = shopify)"
                },
                "referenceId": {
                    "type": "integer",
                    "description": "ID da referência (padrão 0)",
                    "default": 0
                }
            },
            "required": [
                "productCodeList",
                "typeCode",
                "classificationCode"
            ]
        },
    ),
    types.Tool(
        name="totvs_create_product_value",
        description=(
            "⚠️ ESCRITA — Inclui preço ou custo de produto (quando ainda não existe). Use totvs_get_context para obter os códigos válidos."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "productCode": {
                    "type": "integer",
                    "description": "Código do produto"
                },
                "valueCode": {
                    "type": "integer",
                    "description": "Código do tipo de preço ou custo"
                },
                "valueType": {
                    "type": "integer",
                    "description": "Tipo do valor conforme enum da API"
                },
                "value": {
                    "type": "number",
                    "description": "Valor"
                }
            },
            "required": [
                "branchCode",
                "productCode",
                "valueCode",
                "value"
            ]
        },
    ),
    types.Tool(
        name="totvs_update_product_price",
        description=(
            "⚠️ ESCRITA — Altera preço OU custo de produto. DEPRECATED em v3.1: prefira totvs_update_product_price_only ou totvs_update_product_cost. Esta tool ainda funciona — sem valueType assume Price; passe valueType='Cost' (ou 'C') pra custo."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer"
                },
                "branchCode": {
                    "type": "integer",
                    "description": "Padrão do .env se omitido"
                },
                "valueType": {
                    "type": "string",
                    "enum": [
                        "Price",
                        "Cost",
                        "P",
                        "C"
                    ],
                    "description": "Price/P = preço de venda; Cost/C = custo. Default: Price."
                },
                "valueCode": {
                    "type": "integer",
                    "description": "Código da tabela (1, 2, 3...)"
                },
                "value": {
                    "type": "number"
                }
            },
            "required": [
                "productCode",
                "valueCode",
                "value"
            ]
        },
        annotations=WRITE_TOOL_ANNOTATIONS,
    ),
    types.Tool(
        name="totvs_update_product_price_only",
        description=(
            "⚠️ ESCRITA — Atualiza PREÇO DE VENDA do produto. valueType='Price' é injetado automaticamente. Faz upsert: tenta UPDATE; se não existe, faz CREATE. Modo simples: passe productCode + valueCode + value. Modo lote: products[]={productCode, values:[{branchCode, valueCode, value}]}. Para custo use totvs_update_product_cost."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer"
                },
                "branchCode": {
                    "type": "integer",
                    "description": "Padrão do .env se omitido"
                },
                "valueCode": {
                    "type": "integer",
                    "description": "Tabela de preço (consulte priceTypes em totvs_get_context)"
                },
                "value": {
                    "type": "number"
                },
                "products": {
                    "type": "array",
                    "description": "Modo lote (alternativo)",
                    "items": {
                        "type": "object"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_update_product_cost",
        description=(
            "⚠️ ESCRITA — Atualiza CUSTO do produto. valueType='Cost' é injetado automaticamente. Faz upsert: tenta UPDATE; se não existe, faz CREATE. Para preço use totvs_update_product_price_only."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer"
                },
                "branchCode": {
                    "type": "integer",
                    "description": "Padrão do .env se omitido"
                },
                "valueCode": {
                    "type": "integer"
                },
                "value": {
                    "type": "number"
                },
                "products": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                }
            }
        },
    ),
    types.Tool(
        name="totvs_search_promotions",
        description="Consulta promoções de produto (PRDFM002) por filial, código, classificação, situação (Open/Blocked/Closed) e período. branchCode é obrigatório. Use para descobrir o promotionCode e os itens (produto + valor de promoção) antes de alterar com totvs_update_promotion_price.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {"type": "integer", "description": "Código da empresa (obrigatório)"},
                "promotionCode": {"type": "integer", "description": "Código da promoção"},
                "classificationTypeCode": {"type": "integer", "description": "Tipo de classificação do produto vinculado"},
                "classificationCode": {"type": "string", "description": "Classificação do produto vinculado"},
                "status": {"type": "string", "enum": ["Open", "Blocked", "Closed"], "description": "Situação da promoção"},
                "startDate": {"type": "string", "description": "Início do período da promoção"},
                "endDate": {"type": "string", "description": "Fim do período da promoção"},
                "startChangeDate": {"type": "string"},
                "endChangeDate": {"type": "string"},
                "page": {"type": "integer", "default": 1},
                "pageSize": {"type": "integer", "default": 500},
                "fields": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["branchCode"]
        },
    ),
    types.Tool(
        name="totvs_update_promotion_price",
        description="⚠️ ESCRITA — Altera o valor de promoção de produto (PRDFM002). Contrato: branchCode + promotionCode + items[]={productCode, promotionValue}. Modo simples: branchCode + promotionCode + productCode + promotionValue. Descubra o promotionCode com totvs_search_promotions. Para retirar o desconto, ajuste o promotionValue (ex.: igual ao preço normal).",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer",
                    "description": "Código da filial"
                },
                "promotionCode": {
                    "type": "integer",
                    "description": "Código da promoção (veja totvs_search_promotions)"
                },
                "productCode": {
                    "type": "integer",
                    "description": "Modo simples: código do produto a alterar"
                },
                "promotionValue": {
                    "type": "number",
                    "description": "Valor da promoção para o produto"
                },
                "items": {
                    "type": "array",
                    "description": "Modo lote: [{productCode, promotionValue}]",
                    "items": {"type": "object"}
                }
            },
            "required": [
                "branchCode",
                "promotionCode"
            ]
        },
        annotations=WRITE_TOOL_ANNOTATIONS,
    ),
    types.Tool(
        name="totvs_search_product_codes",
        description=(
            "Lista de produtos com filtro — retorna apenas código e dados básicos. Use fields para reduzir tokens."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_search_product_costs",
        description="Custos de produtos por filtro. Use fields para reduzir tokens.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "referenceCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "costCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                },
                "fields": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Lista opcional de campos a retornar. Reduz tokens. Suporta notação aninhada."
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_category",
        description="Categorias de produtos disponíveis.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_product_classifications",
        description="Classificações de produtos e seus tipos.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_get_measurement_units",
        description="Unidades de medida disponíveis.",
        inputSchema={
            "type": "object",
            "properties": {}
        },
    ),
    types.Tool(
        name="totvs_search_omni_changed_balances",
        description="Saldos de estoque alterados para sincronização omni-channel.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                },
                "startChangeDate": {
                    "type": "string"
                },
                "endChangeDate": {
                    "type": "string"
                },
                "page": {
                    "type": "integer",
                    "default": 1
                },
                "pageSize": {
                    "type": "integer",
                    "default": 100
                }
            }
        },
    ),
    types.Tool(
        name="totvs_update_product_data",
        description=(
            "⚠️ ESCRITA — Atualiza dados gerais de produto (peso, NCM, CST, etc). Auto-roteamento: se passar productCode (1 produto) → PUT /products/{code}/{branchCode} (simples); se passar productCodeList ou groupCode → PUT /data (batch com filtros). Campos: weight, ncmCode, cstCode, cestCode, prefixEanGtin, measuredUnit, isInactive, isFinishedProduct, isRawMaterial, isBulkMaterial, isOwnProduction."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer",
                    "description": "Modo simples (1 produto)"
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "description": "Modo batch"
                },
                "branchCode": {
                    "type": "integer"
                },
                "barCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "groupCode": {
                    "type": "string"
                },
                "referenceCode": {
                    "type": "string"
                },
                "weight": {
                    "type": "number",
                    "description": "Peso em kg"
                },
                "ncmCode": {
                    "type": "string"
                },
                "measuredUnit": {
                    "type": "string"
                },
                "cstCode": {
                    "type": "string"
                },
                "cestCode": {
                    "type": "string"
                },
                "prefixEanGtin": {
                    "type": "string"
                },
                "isInactive": {
                    "type": "boolean"
                },
                "isFinishedProduct": {
                    "type": "boolean"
                },
                "isRawMaterial": {
                    "type": "boolean"
                },
                "isBulkMaterial": {
                    "type": "boolean"
                },
                "isOwnProduction": {
                    "type": "boolean"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_update_product_simple",
        description=(
            "⚠️ ESCRITA — Atualiza dados de UM produto específico. Endpoint validado em produção (MOOUI alterar_peso.py). Use pra: peso, NCM, CST, flags. Para múltiplos produtos use totvs_update_product_data."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer"
                },
                "branchCode": {
                    "type": "integer"
                },
                "weight": {
                    "type": "number"
                },
                "ncmCode": {
                    "type": "string"
                },
                "cstCode": {
                    "type": "string"
                },
                "cestCode": {
                    "type": "string"
                },
                "prefixEanGtin": {
                    "type": "string"
                },
                "isInactive": {
                    "type": "boolean"
                },
                "isFinishedProduct": {
                    "type": "boolean"
                },
                "isRawMaterial": {
                    "type": "boolean"
                },
                "isBulkMaterial": {
                    "type": "boolean"
                },
                "isOwnProduction": {
                    "type": "boolean"
                }
            },
            "required": [
                "productCode"
            ]
        },
    ),
    types.Tool(
        name="totvs_update_product_branch_info_batch",
        description=(
            "⚠️ ESCRITA — Atualiza dados em LOTE de produtos numa filial. Endpoint PUT /branch-info/{branchCode}. Útil pra ativar/desativar muitos produtos."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                },
                "productCodeList": {
                    "type": "array",
                    "items": {
                        "type": "integer"
                    }
                },
                "barCodeList": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    }
                },
                "groupCode": {
                    "type": "string"
                },
                "referenceCode": {
                    "type": "string"
                },
                "isInactive": {
                    "type": "boolean"
                },
                "isFinishedProduct": {
                    "type": "boolean"
                },
                "isRawMaterial": {
                    "type": "boolean"
                },
                "isBulkMaterial": {
                    "type": "boolean"
                },
                "isOwnProduction": {
                    "type": "boolean"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_create_product_barcode",
        description="⚠️ Inclui código de barras para produto.",
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer"
                },
                "barcode": {
                    "type": "string"
                },
                "barcodeType": {
                    "type": "string"
                }
            },
            "required": [
                "productCode",
                "barcode"
            ]
        },
    ),
    types.Tool(
        name="totvs_update_barcode",
        description="⚠️ ESCRITA — Altera código de barras existente.",
        inputSchema={
            "type": "object",
            "properties": {
                "productCode": {
                    "type": "integer"
                },
                "oldBarcode": {
                    "type": "string"
                },
                "newBarcode": {
                    "type": "string"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_create_reference",
        description=(
            "⚠️ ESCRITA — Cria nova referência de produto (InsertReferenceCommand). Exige "
            "confirmação explícita do usuário. Campos obrigatórios: referenceSettingsCode, "
            "gridCode, groups[], branchs[], skus[]. referenceSettingsCode (\"código da "
            "máscara\", campo \"Código nível\" do PRDFM236) só existe na tela de cadastro do "
            "TOTVS desktop — não há endpoint de leitura que o exponha; peça ao usuário."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "referenceSettingsCode": {
                    "type": "integer",
                    "description": "Código da máscara de referência (\"Código nível\" no PRDFM236 do TOTVS desktop). Não é descobrível via API."
                },
                "referenceName": {"type": "string", "description": "Nome/descrição da referência"},
                "gridCode": {"type": "integer", "description": "Código da grade (consulte totvs_get_product_grid)"},
                "observation": {"type": "string"},
                "groups": {
                    "type": "array",
                    "description": "Hierarquia grupo/subgrupo/referência que compõe o código final concatenado (ex.: 66+241+21001 = 6624121001).",
                    "items": {
                        "type": "object",
                        "properties": {
                            "levelNumber": {"type": "integer", "description": "1=grupo, 2=subgrupo, 3=referência única, etc."},
                            "groupCode": {"type": "string"},
                            "groupName": {"type": "string"},
                        },
                    },
                },
                "branchs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "branchCode": {"type": "integer"},
                            "isOwnProduction": {"type": "boolean"},
                            "isInactive": {"type": "boolean"},
                            "isFinishedProduct": {"type": "boolean"},
                            "isRawMaterial": {"type": "boolean"},
                            "isBulkMaterial": {"type": "boolean"},
                            "isFractionalQuantity": {"type": "boolean"},
                        },
                    },
                },
                "skus": {
                    "type": "array",
                    "description": "Uma entrada por cor/tamanho (SKU) desta referência.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "productCode": {"type": "integer", "description": "Omitir para auto-gerar"},
                            "productName": {"type": "string"},
                            "colorCode": {"type": "string"},
                            "sizeName": {"type": "string"},
                            "ncmCode": {"type": "string"},
                            "measuredUnit": {"type": "string"},
                            "cstCode": {
                                "type": "string",
                                "description": "National, Foreing, ForeingDomesticallyAcquired, NationalWithImportContent, NationalProduction, NationalWithLowerImportContent, ForeingDirectImport, ForeingAcquiredInternally, NationalWithSuperiorImportContent",
                            },
                            "weight": {"type": "number"},
                            "prefixEanGtin": {"type": "string"},
                            "cestCode": {"type": "string"},
                            "conservationInstructionCode": {"type": "integer"},
                            "classifications": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "typeCode": {"type": "integer"},
                                        "code": {"type": "string"},
                                    },
                                },
                            },
                            "suppliers": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "supplierCpfCnpj": {"type": "string"},
                                        "originalCode": {"type": "string", "description": "Código do produto no fornecedor"},
                                        "isMainSupplier": {"type": "boolean"},
                                    },
                                },
                            },
                            "barCodes": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "code": {"type": "string"},
                                        "quantity": {"type": "number"},
                                        "isMainCode": {"type": "boolean"},
                                    },
                                },
                            },
                            "values": {
                                "type": "array",
                                "description": "Preço/custo do SKU.",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "branchCode": {"type": "integer"},
                                        "valueType": {"type": "string", "description": "Cost ou Price"},
                                        "valueCode": {"type": "integer"},
                                        "value": {"type": "number"},
                                    },
                                },
                            },
                        },
                        "required": ["colorCode", "measuredUnit", "productName", "sizeName"],
                    },
                },
                "referenceWeb": {
                    "type": "object",
                    "description": "Dados de webservice/e-commerce da referência.",
                    "properties": {
                        "status": {"type": "integer", "description": "1 = Ativo, 2 = Bloqueado (enum numérico na API real, apesar do Swagger listar nomes)"},
                        "description": {"type": "string"},
                        "weight": {"type": "number"},
                        "height": {"type": "number"},
                        "width": {"type": "number"},
                        "length": {"type": "number"},
                        "packWeight": {"type": "number"},
                        "packHeight": {"type": "number"},
                        "packWidth": {"type": "number"},
                        "packLength": {"type": "number"},
                    },
                },
            },
            "required": ["referenceSettingsCode", "gridCode", "groups", "branchs", "skus"],
        },
        annotations=WRITE_TOOL_ANNOTATIONS,
    ),
    types.Tool(
        name="totvs_create_classification_type",
        description=(
            "⚠️ ESCRITA — Cria um novo tipo de classificação (agrupador). Diferente de GET /classifications (consulta)."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "typeCode": {
                    "type": "integer"
                },
                "description": {
                    "type": "string"
                },
                "isInactive": {
                    "type": "boolean"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_create_product_batch",
        description="⚠️ Inclui lote e item de lote de produto.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                },
                "productCode": {
                    "type": "integer"
                },
                "batchCode": {
                    "type": "string"
                },
                "quantity": {
                    "type": "number"
                }
            },
            "required": [
                "branchCode",
                "productCode",
                "batchCode"
            ]
        },
    ),
    types.Tool(
        name="totvs_update_product_batch_info",
        description="⚠️ ESCRITA — Altera dados de item de lote.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                },
                "batchCode": {
                    "type": "integer"
                },
                "sequence": {
                    "type": "integer"
                },
                "batchItemBarCode": {
                    "type": "string"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_create_product_batch_preferential_sales_order",
        description="⚠️ ESCRITA — Cadastra relacionamento de item de lote com pedido de venda preferencial.",
        inputSchema={
            "type": "object",
            "properties": {
                "branchCode": {
                    "type": "integer"
                },
                "batchCode": {
                    "type": "integer"
                },
                "sequence": {
                    "type": "integer"
                },
                "batchItemBarCode": {
                    "type": "string"
                },
                "orderCode": {
                    "type": "integer"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_upsert_product_color",
        description="⚠️ ESCRITA — Inclui ou altera dados de cor.",
        inputSchema={
            "type": "object",
            "properties": {
                "code": {
                    "type": "string"
                },
                "description": {
                    "type": "string"
                },
                "isInactive": {
                    "type": "boolean"
                }
            }
        },
    ),
    types.Tool(
        name="totvs_create_product_grid",
        description="⚠️ ESCRITA — Inclui dados de grade.",
        inputSchema={
            "type": "object",
            "properties": {
                "gridCode": {
                    "type": "integer"
                },
                "description": {
                    "type": "string"
                },
                "sizes": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                }
            }
        },
    ),
]

ROUTES: dict[str, str] = {
    "totvs_search_products": "search_products",
    "totvs_get_product": "get_product",
    "totvs_search_product_balances": "search_balances",
    "totvs_search_product_prices": "search_prices",
    "totvs_search_price_tables": "search_price_tables",
    "totvs_search_product_references": "search_references",
    "totvs_get_product_grid": "get_grid",
    "totvs_search_product_colors": "search_colors",
    "totvs_search_product_batch": "search_batch",
    "totvs_get_kardex_movement": "get_kardex_movement",
    "totvs_search_product_compositions": "search_compositions",
    "totvs_get_product_additional_field_types": "get_additional_field_types",
    "totvs_get_product_classification_types": "get_classification_types",
    "totvs_get_product_composition_group_product": "get_composition_group_product",
    "totvs_get_product_composition_product": "get_composition_product",
    "totvs_get_product_instruction_items": "get_instruction_items",
    "totvs_get_product_price_table_scales": "get_price_table_scales",
    "totvs_get_product_grouper_configurations": "get_product_grouper_configurations",
    "totvs_create_product_classification": "create_classification_relationship",
    "totvs_create_product_value": "create_product_value",
    "totvs_update_product_price": "update_product_price",
    "totvs_update_product_price_only": "update_product_price_only",
    "totvs_update_product_cost": "update_product_cost",
    "totvs_search_promotions": "search_promotions",
    "totvs_update_promotion_price": "update_promotion_price",
    "totvs_search_product_codes": "search_product_codes",
    "totvs_search_product_costs": "search_costs",
    "totvs_get_product_category": "get_category",
    "totvs_get_product_classifications": "get_classifications",
    "totvs_get_measurement_units": "get_measurement_units",
    "totvs_search_omni_changed_balances": "search_omni_changed_balances",
    "totvs_update_product_data": "update_product_data",
    "totvs_update_product_simple": "update_product_simple",
    "totvs_update_product_branch_info_batch": "update_product_branch_info_batch",
    "totvs_create_product_barcode": "create_barcode",
    "totvs_update_barcode": "update_barcode",
    "totvs_create_reference": "create_reference",
    "totvs_create_classification_type": "create_classification_type",
    "totvs_create_product_batch": "create_batch",
    "totvs_update_product_batch_info": "update_batch_info",
    "totvs_create_product_batch_preferential_sales_order": "create_batch_preferential_sales_order",
    "totvs_upsert_product_color": "upsert_color",
    "totvs_create_product_grid": "create_grid",
}