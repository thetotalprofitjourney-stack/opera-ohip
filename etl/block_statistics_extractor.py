"""
Extractor de block_statistics desde Opera OHIP BLK API.

Endpoint: GET /blk/v1/hotels/{hotelId}/blocks/{blockId}
collectionFormat: multi  →  fetchInstructions se repite por cada valor
"""

import requests
from datetime import datetime, timezone
from typing import Optional


# ─── Llamada a la API ────────────────────────────────────────────────────────

FETCH_INSTRUCTIONS = [
    "Block",
    "SummaryStatistics",
    "PrimaryOwners",
    "PrimaryProfiles",
    "PrimaryRates",
]


def fetch_block(
    hotel_id: str,
    block_id: str,
    base_url: str,
    headers: dict,
    session: Optional[requests.Session] = None,
) -> dict:
    """
    Llama a la API y devuelve el dict listo para upsert en block_statistics.
    Usa session para reutilizar conexión TCP en iteraciones masivas de blockIds.
    """
    url = f"{base_url}/blk/v1/hotels/{hotel_id}/blocks/{block_id}"

    # collectionFormat=multi: mismo nombre de param repetido
    params = [("fetchInstructions", fi) for fi in FETCH_INSTRUCTIONS]

    caller = session or requests
    resp = caller.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()

    return parse_block_response(resp.json())


# ─── Parser ──────────────────────────────────────────────────────────────────

def parse_block_response(data: dict) -> dict:
    """
    Extrae todos los campos del DDL block_statistics desde la respuesta raw de la API.
    Todos los campos opcionales devuelven None si no existen en el JSON.
    """
    block = data["blocks"]["blockInfo"][0]["block"]

    # ── Clave ────────────────────────────────────────────────────────────────
    block_id = next(
        (int(b["id"]) for b in block.get("blockIdList", [])
         if b.get("idContext") == "OPERA"),
        None,
    )
    hotel_id = block.get("hotelId")

    # ── blockDetails ─────────────────────────────────────────────────────────
    bd = block.get("blockDetails") or {}

    block_code           = bd.get("blockCode")
    block_name           = bd.get("blockName")
    catering_only_block  = bd.get("cateringOnlyBlock")
    block_classification = bd.get("blockClassification")

    ts         = bd.get("timeSpan") or {}
    start_date = ts.get("startDate")
    end_date   = ts.get("endDate")

    cutoff_date       = bd.get("cutOffDate")
    cancellation_date = _dig(bd, "cancellationDetails", "date")

    block_status = _dig(bd, "blockStatus", "bookingStatus", "code")
    market_code  = _dig(bd, "marketCode", "code")
    source_code  = _dig(bd, "sourceOfSale", "code")
    booking_type = _dig(bd, "bookingType", "code")
    currency_code = bd.get("currencyCode")

    # ── masterBlockInfo (nivel raíz del bloque, no dentro de blockDetails) ───
    mbi = block.get("masterBlockInfo") or {}
    master_block_id = next(
        (int(b["id"]) for b in mbi.get("blockIdList", [])
         if b.get("idContext") == "OPERA"),
        None,
    ) if mbi else None

    # ── PrimaryOwners ────────────────────────────────────────────────────────
    po = bd.get("primaryOwners") or {}
    block_owner_code    = _dig(po, "blockOwner",   "ownerCode")
    rooms_owner_code    = _dig(po, "roomsOwner",   "ownerCode")
    catering_owner_code = _dig(po, "cateringOwner", "ownerCode")

    # ── PrimaryProfiles ──────────────────────────────────────────────────────
    pp = bd.get("primaryProfiles") or {}
    primary_account_name = _dig(pp, "account", "profile", "companyName")

    contact_name = _dig(pp, "contact", "profile", "name") or {}
    primary_contact_name = " ".join(filter(None, [
        contact_name.get("givenName"),
        contact_name.get("surname"),
    ])) or None

    # ── PrimaryRates ─────────────────────────────────────────────────────────
    pr = bd.get("primaryRatePlanCodes") or {}
    rate_plan_code = _dig(pr, "blockRatePlanCode", "code")

    # ── catering ─────────────────────────────────────────────────────────────
    catering = block.get("catering") or {}
    catering_status = _dig(catering, "cateringStatus", "bookingStatus", "code")

    # True si el bloque tiene catering configurado en OPERA (tiene estado de catering).
    # Usado para decidir si lanzar la llamada a EVM para obtener los eventos individuales.
    has_catering = catering_status is not None

    # ── SummaryStatistics ────────────────────────────────────────────────────
    stats = {s["statisticType"]: s for s in block.get("statistics", [])}

    def _stat(stat_type: str, field: str):
        return (stats.get(stat_type) or {}).get(field)

    def _rev(stat_type: str, field: str):
        return _dig(stats.get(stat_type) or {}, "revenueSummary", field)

    return {
        # ── clave
        "block_id":                   block_id,
        "hotel_id":                   hotel_id,
        # ── identidad
        "block_code":                 block_code,
        "block_name":                 block_name,
        "catering_only_block":        catering_only_block,
        "block_classification":       block_classification,
        "master_block_id":            master_block_id,
        # ── fechas
        "start_date":                 start_date,
        "end_date":                   end_date,
        "cutoff_date":                cutoff_date,
        "cancellation_date":          cancellation_date,
        # ── estado
        "block_status":               block_status,
        "catering_status":            catering_status,
        # ── segmentación
        "market_code":                market_code,
        "source_code":                source_code,
        "booking_type":               booking_type,
        "currency_code":              currency_code,
        # ── owners
        "block_owner_code":           block_owner_code,
        "rooms_owner_code":           rooms_owner_code,
        "catering_owner_code":        catering_owner_code,
        # ── perfiles
        "primary_account_name":       primary_account_name,
        "primary_contact_name":       primary_contact_name,
        # ── rate
        "rate_plan_code":             rate_plan_code,
        # ── flag catering (→ decide si llamar a EVM)
        "has_catering":               has_catering,
        # ── Potential
        "pot_rooms_sold":             _stat("Potential", "roomsSold"),
        "pot_avg_room_rate":          _stat("Potential", "avgRoomRate"),
        "pot_room_revenue":           _rev("Potential", "roomRevenue"),
        "pot_fnb_revenue":            _rev("Potential", "foodAndBeverageRevenue"),
        "pot_other_revenue":          _rev("Potential", "otherRevenue"),
        "pot_catering_revenue":       _rev("Potential", "cateringRevenue"),
        "pot_catering_other_revenue": _rev("Potential", "cateringOtherRevenue"),
        "pot_total_revenue":          _rev("Potential", "totalRevenue"),
        # ── Actual
        "act_rooms_sold":             _stat("Actual", "roomsSold"),
        "act_avg_room_rate":          _stat("Actual", "avgRoomRate"),
        "act_room_revenue":           _rev("Actual", "roomRevenue"),
        "act_fnb_revenue":            _rev("Actual", "foodAndBeverageRevenue"),
        "act_other_revenue":          _rev("Actual", "otherRevenue"),
        "act_catering_revenue":       _rev("Actual", "cateringRevenue"),
        "act_catering_other_revenue": _rev("Actual", "cateringOtherRevenue"),
        "act_total_revenue":          _rev("Actual", "totalRevenue"),
        # ── Variance
        "var_rooms_sold":             _stat("Variance", "roomsSold"),
        "var_avg_room_rate":          _stat("Variance", "avgRoomRate"),
        "var_room_revenue":           _rev("Variance", "roomRevenue"),
        "var_fnb_revenue":            _rev("Variance", "foodAndBeverageRevenue"),
        "var_other_revenue":          _rev("Variance", "otherRevenue"),
        "var_catering_revenue":       _rev("Variance", "cateringRevenue"),
        "var_catering_other_revenue": _rev("Variance", "cateringOtherRevenue"),
        "var_total_revenue":          _rev("Variance", "totalRevenue"),
        # ── auditoría
        "last_fetched_at":            datetime.now(timezone.utc),
    }


# ─── Helper ──────────────────────────────────────────────────────────────────

def _dig(obj, *keys):
    """Acceso seguro a dicts anidados. Devuelve None si algún nivel no existe."""
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


# ─── Uso de ejemplo ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    # Prueba con los JSONs de ejemplo (solo tienen SummaryStatistics,
    # los campos de blockDetails quedarán None hasta tener la llamada completa)
    sample_path = "sample_424693.json"
    with open(sample_path) as f:
        raw = json.load(f)

    row = parse_block_response(raw)
    for k, v in row.items():
        print(f"  {k:<35} {v}")
