"""
GET /product/v2/kardex-movement exige BalanceType (sem ele: 400 'Empty field BalanceType').
A tool manda 1 (FÍSICO) por padrão e respeita o valor informado.
"""

import pytest
import respx
from httpx import Response

from conftest import TOTVS_BASE, TOKEN_URL

KARDEX_URL = f"{TOTVS_BASE}/api/totvsmoda/product/v2/kardex-movement"


def _mock_oauth():
    respx.post(TOKEN_URL).mock(
        return_value=Response(200, json={
            "access_token": "fake", "expires_in": 3600, "token_type": "Bearer"
        })
    )


def _tools(client):
    from tools.product import ProductTools
    return ProductTools(client)


@pytest.mark.asyncio
@respx.mock
async def test_kardex_defaults_balance_type_to_physical(client):
    _mock_oauth()
    route = respx.get(KARDEX_URL).mock(return_value=Response(200, json={"items": []}))

    await _tools(client).get_kardex_movement({
        "branchCode": 1, "productCode": 14806,
        "startDate": "2026-11-01", "endDate": "2026-11-30",
    })

    assert route.calls.last.request.url.params["balanceType"] == "1"


@pytest.mark.asyncio
@respx.mock
async def test_kardex_keeps_informed_balance_type(client):
    _mock_oauth()
    route = respx.get(KARDEX_URL).mock(return_value=Response(200, json={"items": []}))

    await _tools(client).get_kardex_movement({
        "branchCode": 1, "productCode": 14806,
        "startDate": "2026-11-01", "endDate": "2026-11-30", "balanceType": 2,
    })

    assert route.calls.last.request.url.params["balanceType"] == "2"
