"""Hybrid inventory search: exact SQL filters + pgvector similarity ranking.

Why both? Filters guarantee hard facts (a "3 BHK under 2 crore" never returns a
4 BHK at 3 crore). The vector part ranks what is left by meaning, so soft wishes
like "quiet, near the metro, good for kids" still find the closest flats.
"""
import time
from typing import Any

import asyncpg

from .embeddings import embed_query, to_pgvector

CITY_ALIASES = {
    "gurgaon": "Gurgaon", "gurugram": "Gurgaon", "ggn": "Gurgaon",
    "delhi": "Delhi", "new delhi": "Delhi", "dilli": "Delhi",
}
AMENITY_ALIASES = {
    "swimming pool": "pool", "swimming": "pool", "gymnasium": "gym", "fitness": "gym",
    "club house": "clubhouse", "club": "clubhouse", "play area": "kids play area",
    "children": "kids play area", "kids": "kids play area", "ev": "ev charging",
    "metro": "metro nearby", "lifts": "lift", "elevator": "lift", "park": "park view",
}
FACINGS = {"north", "south", "east", "west", "north-east", "north-west", "south-east", "south-west"}


def _num(value: Any) -> float | None:
    """The LLM sometimes sends numbers as strings ("2", "2 crore") or "null"."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    text = str(value).lower().replace(",", "").replace("crore", "").replace("cr", "").strip()
    try:
        number = float(text)
    except ValueError:
        return None
    return number if number > 0 else None


def normalize_filters(
    *, bhk=None, city=None, locality=None, min_price_cr=None, max_price_cr=None,
    facing=None, amenities=None,
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    bhk_num = _num(bhk)
    if bhk_num:
        out["bhk"] = int(bhk_num)

    city_key = str(city or "").strip().lower()
    if city_key in CITY_ALIASES:
        out["city"] = CITY_ALIASES[city_key]

    loc = str(locality or "").strip()
    if loc.lower() in CITY_ALIASES:  # the model put the city in the locality slot
        out.setdefault("city", CITY_ALIASES[loc.lower()])
    elif loc and loc.lower() not in {"null", "none", "any"}:
        out["locality"] = loc

    lo, hi = _num(min_price_cr), _num(max_price_cr)
    if lo:
        out["min_price_cr"] = lo
    if hi:
        out["max_price_cr"] = hi

    face = str(facing or "").strip().lower().replace(" ", "-")
    if face in FACINGS:
        out["facing"] = face

    if isinstance(amenities, str):
        amenities = [a for a in amenities.split(",")]
    cleaned = []
    for a in amenities or []:
        key = str(a).strip().lower()
        if key and key not in {"null", "none"}:
            cleaned.append(AMENITY_ALIASES.get(key, key))
    if cleaned:
        out["amenities"] = sorted(set(cleaned))
    return out


def filter_tags(filters: dict[str, Any]) -> list[str]:
    """Short labels for the UI pills, e.g. ['3 BHK', 'Golf Course Road', 'Gym']."""
    tags = []
    if "bhk" in filters:
        tags.append(f"{filters['bhk']} BHK")
    if "locality" in filters:
        tags.append(filters["locality"].title())
    if "city" in filters:
        tags.append(filters["city"])
    if "min_price_cr" in filters and "max_price_cr" in filters:
        tags.append(f"₹{filters['min_price_cr']:g}–{filters['max_price_cr']:g} Cr")
    elif "max_price_cr" in filters:
        tags.append(f"Under ₹{filters['max_price_cr']:g} Cr")
    elif "min_price_cr" in filters:
        tags.append(f"Above ₹{filters['min_price_cr']:g} Cr")
    if "facing" in filters:
        tags.append(f"{filters['facing'].title()} facing")
    tags += [a.title() for a in filters.get("amenities", [])]
    return tags


def build_where(filters: dict[str, Any]) -> tuple[str, list[Any]]:
    where = ["f.status = 'available'"]
    args: list[Any] = []

    def add(cond: str, value: Any) -> None:
        args.append(value)
        where.append(cond.format(n=f"${len(args)}"))

    if "bhk" in filters:
        add("f.bhk = {n}", filters["bhk"])
    if "city" in filters:
        add("p.city = {n}", filters["city"])
    if "locality" in filters:
        add("(p.locality ILIKE {n} OR p.name ILIKE {n})", f"%{filters['locality']}%")
    if "min_price_cr" in filters:
        add("f.price_cr >= {n}", filters["min_price_cr"])
    if "max_price_cr" in filters:
        add("f.price_cr <= {n}", filters["max_price_cr"])
    if "facing" in filters:
        add("lower(f.facing) = {n}", filters["facing"])
    for amenity in filters.get("amenities", []):
        add("EXISTS (SELECT 1 FROM unnest(p.amenities) a WHERE a ILIKE {n})", f"%{amenity}%")
    return " AND ".join(where), args


async def search_inventory(
    pool: asyncpg.Pool, query: str, filters: dict[str, Any], limit: int = 6
) -> dict[str, Any]:
    started = time.perf_counter()
    where, args = build_where(filters)
    vector = to_pgvector(await embed_query(query or " ".join(filter_tags(filters)) or "flat"))
    q = f"${len(args) + 1}"
    lim = f"${len(args) + 2}"
    async with pool.acquire() as conn:
        count = await conn.fetchval(
            f"SELECT count(*) FROM flats f JOIN projects p ON p.id = f.project_id WHERE {where}", *args
        )
        rows = await conn.fetch(
            f"""
            SELECT f.id, p.name AS project, p.kind, p.locality, p.city, p.possession, p.amenities,
                   f.tower, f.flat_no, f.bhk, f.floor, f.facing, f.sqft, f.price_cr, f.parking,
                   1 - (f.embedding <=> {q}::vector) AS score
            FROM flats f JOIN projects p ON p.id = f.project_id
            WHERE {where}
            ORDER BY f.embedding <=> {q}::vector
            LIMIT {lim}
            """,
            *args, vector, limit,
        )
    results = [
        {
            "id": r["id"], "project": r["project"], "kind": r["kind"], "locality": r["locality"],
            "city": r["city"], "possession": r["possession"], "amenities": list(r["amenities"]),
            "tower": r["tower"], "flat_no": r["flat_no"], "bhk": r["bhk"], "floor": r["floor"],
            "facing": r["facing"], "sqft": r["sqft"], "price_cr": float(r["price_cr"]),
            "parking": r["parking"], "score": round(float(r["score"]), 3),
        }
        for r in rows
    ]
    return {
        "count": count,
        "results": results,
        "filters": filters,
        "tags": filter_tags(filters),
        "ms": round((time.perf_counter() - started) * 1000),
    }
