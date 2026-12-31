"""What the drivers cost at the door: destination VAT and shipping per EU country.

shortcut: one shop, because every priced driver links to it; add a second table when another shop has priced drivers."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import drivers_db

SHIPPING_FILE = Path(__file__).parent.parent / "data" / "shipping.json"


@lru_cache(maxsize=1)
def _table() -> dict[str, Any]:
    return json.loads(SHIPPING_FILE.read_text())


def _from_shop(url: str | None) -> bool:
    host = urlparse(url or "").hostname or ""
    return host == _table()["host"] or host.endswith("." + _table()["host"])


def landed_cost(quantities: dict[str, int]) -> dict[str, Any]:
    """`quantities`: how many of each driver id to buy. Totals are for all of them in one order."""
    if any(q < 1 for q in quantities.values()):
        raise ValueError("driver quantities must be 1 or more")
    drivers = [(drivers_db.require(i), q) for i, q in quantities.items()]
    here = [(d, q) for d, q in drivers if d.price_eur > 0 and _from_shop((d.shop or {}).get("url"))]
    listed = sum(d.price_eur * q for d, q in here)
    t = _table()
    out = []
    for code, c in t["countries"].items():
        goods = listed / (1 + t["price_vat_pct"] / 100) * (1 + c["vat_pct"] / 100)
        free = c["free_from_eur"] is not None and goods >= c["free_from_eur"]
        shipping = 0.0 if free or not here else c["shipping_eur"]
        out.append({"code": code, "name": c["name"], "vat_pct": c["vat_pct"], "goods_eur": round(goods, 2), "shipping_eur": shipping,
                    "free_from_eur": c["free_from_eur"], "total_eur": None if shipping is None else round(goods + shipping, 2)})
    return {"shop": t["shop"], "source": t["source"], "checked": t["checked"], "listed_eur": round(listed, 2),
            "elsewhere": [f"{d.brand} {d.model}" for d, _ in drivers if d not in [x for x, _ in here]],
            "countries": out}
