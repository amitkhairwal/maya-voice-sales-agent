"""Fill the database with fictional Gurgaon + Delhi inventory and demo call history.

Run from backend/:   .venv/bin/python seed.py            (inventory + demo history)
                     .venv/bin/python seed.py --no-history
All projects, people and calls are made up.
"""
import asyncio
import random
import sys
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.db import create_pool
from app.embeddings import embed_sync, to_pgvector

R = random.Random(42)

# name, kind, city, locality, rate per sq ft (INR), amenities, possession, bhk mix, towers, floors
PROJECTS = [
    ("Nestora Skyline", "apartment", "Gurgaon", "Golf Course Extension Road, Sector 65", 16500,
     ["gym", "pool", "clubhouse", "kids play area", "power backup", "ev charging"], "Ready to move", [2, 3, 3, 4], ["North", "South"], 28),
    ("Nestora Aravali Heights", "apartment", "Gurgaon", "Golf Course Road, Sector 54", 23000,
     ["gym", "pool", "spa", "clubhouse", "tennis court", "concierge", "power backup"], "Ready to move", [3, 4, 4, 5], ["Tower A", "Tower B"], 35),
    ("Nestora Meridian", "apartment", "Gurgaon", "Dwarka Expressway, Sector 106", 11800,
     ["gym", "pool", "clubhouse", "jogging track", "kids play area"], "December 2027", [2, 3, 3, 4], ["East", "West"], 30),
    ("Nestora Greenwood", "apartment", "Gurgaon", "Sohna Road, Sector 48", 10200,
     ["gym", "park view", "jogging track", "power backup", "security"], "Ready to move", [2, 2, 3, 3], ["Block 1", "Block 2"], 18),
    ("Nestora Horizon", "apartment", "Gurgaon", "New Gurgaon, Sector 84", 8600,
     ["gym", "pool", "kids play area", "jogging track", "power backup"], "June 2027", [2, 3, 3], ["Tower 1", "Tower 2"], 22),
    ("Nestora Vasant Residency", "apartment", "Delhi", "Vasant Kunj", 24500,
     ["gym", "park view", "security", "power backup", "metro nearby"], "Ready to move", [2, 3, 3, 4], ["North", "South"], 12),
    ("Nestora Dwarka Greens", "apartment", "Delhi", "Dwarka Sector 19B", 13500,
     ["gym", "pool", "clubhouse", "metro nearby", "kids play area"], "Ready to move", [2, 3, 3, 4], ["A", "B"], 14),
    ("Nestora Rohini Enclave", "apartment", "Delhi", "Rohini Sector 9", 11200,
     ["gym", "park view", "metro nearby", "security"], "March 2027", [1, 2, 2, 3], ["Wing 1", "Wing 2"], 10),
    ("Nestora Saket Square", "builder floor", "Delhi", "Saket", 30000,
     ["lift", "security", "power backup", "metro nearby"], "Ready to move", [3, 3, 4], ["Plot 12", "Plot 14"], 4),
    ("Nestora GK Floors", "builder floor", "Delhi", "Greater Kailash II", 38000,
     ["lift", "security", "power backup", "park view"], "Ready to move", [3, 4, 4], ["Plot 7", "Plot 9"], 4),
]
SIZE = {1: (620, 760), 2: (1050, 1350), 3: (1550, 1950), 4: (2300, 2900), 5: (3400, 4100)}
FACINGS = ["North", "South", "East", "West", "North-East", "South-East"]


def make_flats(project_index: int, p) -> list[dict]:
    name, kind, city, locality, rate, amenities, possession, mix, towers, max_floor = p
    flats = []
    # Builder floors have one unit per floor: 5 floors x 2 plots = 10 possible units.
    target = 26 if kind == "apartment" else 9
    used = set()
    while len(flats) < target:
        tower = R.choice(towers)
        floor = R.randint(0 if kind == "builder floor" else 1, max_floor)
        unit = R.randint(1, 4)
        flat_no = f"{floor}{unit:02d}" if kind == "apartment" else ["Ground", "First", "Second", "Third", "Fourth"][floor]
        if (tower, flat_no) in used:
            continue
        used.add((tower, flat_no))
        bhk = R.choice(mix)
        sqft = R.randint(*SIZE[bhk])
        if kind == "builder floor":
            sqft = int(sqft * 1.25)
        premium = 1 + 0.004 * floor + R.uniform(-0.03, 0.04)
        price_cr = round(sqft * rate * premium / 1e7, 2)
        facing = R.choice(FACINGS)
        parking = 1 if bhk <= 2 else (2 if bhk <= 3 else 3)
        status = "booked" if R.random() < 0.18 else "available"
        floor_word = "ground floor" if floor == 0 else f"floor {floor}"
        description = (
            f"{bhk} BHK {kind} in {name}, {locality}, {city}. {sqft} sq ft on {floor_word}, "
            f"{facing.lower()} facing, {parking} parking, price {price_cr} crore. "
            f"Amenities: {', '.join(amenities)}. Possession: {possession}."
        )
        flats.append(dict(tower=tower, flat_no=flat_no, bhk=bhk, floor=floor, facing=facing, sqft=sqft,
                          price_cr=price_cr, parking=parking, status=status, description=description))
    return flats


# ---------- demo history (so the dashboard is not empty on day one) ----------
CALLERS = ["Rohit Verma", "Priya Nair", "Ankit Bansal", "Neha Kapoor", "Vikram Sethi", "Simran Kaur",
           "Arjun Malhotra", "Pooja Gupta", "Karan Chawla", "Meera Iyer", "Rahul Khanna", "Tanya Arora",
           "Siddharth Jain", "Divya Menon"]
ASKS = [
    ("3 BHK on Golf Course Extension Road with a pool", 3, "Golf Course Extension Road", None, ["pool"]),
    ("2 BHK in Dwarka Expressway under 1.5 crore", 2, "Dwarka Expressway", 1.5, []),
    ("4 BHK on Golf Course Road", 4, "Golf Course Road", None, []),
    ("3 BHK in Vasant Kunj near the metro", 3, "Vasant Kunj", None, ["metro nearby"]),
    ("2 BHK in Rohini under 1.2 crore", 2, "Rohini", 1.2, []),
    ("builder floor in Greater Kailash", None, "Greater Kailash", None, []),
    ("3 BHK on Sohna Road with a gym", 3, "Sohna Road", None, ["gym"]),
    ("2 BHK in New Gurgaon under 1 crore", 2, "New Gurgaon", 1.0, []),
    ("3 BHK in Dwarka Delhi with a clubhouse", 3, "Dwarka Sector 19B", None, ["clubhouse"]),
]
GAPS = ["Is there a home loan tie-up with SBI or HDFC?", "What is the monthly maintenance charge per square foot?",
        "Are pets allowed in Nestora Skyline?", "What is the payment plan for Nestora Meridian?",
        "Is Nestora Rohini Enclave RERA registered, and what is the number?"]
HANDOFF_REASONS = ["Wants to negotiate the price on a Golf Course Road 4 BHK",
                   "Asked to book a site visit this Saturday", "Caller asked to speak to a human"]


async def seed_history(conn) -> None:
    now = datetime.now(timezone.utc)
    for i, name in enumerate(CALLERS):
        ask, bhk, locality, budget, amenities = ASKS[i % len(ASKS)]
        started = now - timedelta(days=R.randint(0, 9), hours=R.randint(0, 9), minutes=R.randint(0, 59))
        if i < 2:
            started = now - timedelta(hours=i + 1)  # a couple of calls today
        filters = {k: v for k, v in {"bhk": bhk, "locality": locality, "max_price_cr": budget,
                                     "amenities": amenities or None}.items() if v}
        count = R.randint(0, 9) if i % 6 == 5 else R.randint(2, 12)
        outcome = ["lead", "answered", "lead", "handoff", "answered", "lead"][i % 6]
        transcript = [
            {"role": "maya", "text": "Hi, this is Maya from Nestora Homes. Are you looking for a home in Gurgaon or Delhi?"},
            {"role": "caller", "text": f"Hi, do you have a {ask}?"},
            {"role": "maya", "text": f"Yes, I found {count} open flats that match. Shall I tell you about the closest ones?" if count
             else "I could not find an exact match right now. Would a nearby locality or a different budget work?"},
            {"role": "caller", "text": "Okay, please share the details and call me back."},
        ]
        summary = f"Caller asked for a {ask}; {count} matches found; outcome: {outcome}."
        call_id = await conn.fetchval(
            """INSERT INTO calls (channel, started_at, ended_at, caller_name, caller_phone, outcome, summary,
                                  transcript, turns, avg_latency_ms)
               VALUES ('browser', $1, $2, $3, $4, $5, $6, $7, 2, $8) RETURNING id""",
            started, started + timedelta(seconds=R.randint(60, 300)),
            name if outcome != "answered" else None,
            f"98{R.randint(10000000, 99999999)}" if outcome != "answered" else None,
            outcome, summary, transcript, R.randint(900, 1800),
        )
        await conn.execute(
            "INSERT INTO searches (call_id, query, filters, result_count, ms, created_at) VALUES ($1, $2, $3, $4, $5, $6)",
            call_id, ask, filters, count, R.randint(15, 60), started,
        )
        if outcome == "lead":
            await conn.execute(
                """INSERT INTO leads (call_id, name, phone, budget_cr, bhk, locality, notes, status, created_at)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)""",
                call_id, name, f"98{R.randint(10000000, 99999999)}", budget, bhk, locality,
                f"Interested in {ask}", R.choice(["new", "new", "follow_up", "site_visit"]), started,
            )
        if outcome == "handoff":
            await conn.execute(
                "INSERT INTO handoffs (call_id, reason, caller_name, caller_phone, created_at) VALUES ($1, $2, $3, $4, $5)",
                call_id, HANDOFF_REASONS[(i // 6) % len(HANDOFF_REASONS)], name, f"98{R.randint(10000000, 99999999)}", started,
            )
        if i < len(GAPS):
            await conn.execute(
                "INSERT INTO knowledge_gaps (call_id, question, created_at) VALUES ($1, $2, $3)", call_id, GAPS[i], started,
            )
    await conn.execute(
        "INSERT INTO handoffs (reason, caller_name, caller_phone, created_at) VALUES ($1, $2, $3, $4)",
        HANDOFF_REASONS[2], "Harsh Vardhan", "9811122233", now - timedelta(minutes=40),
    )


async def seed_all(pool, with_history: bool = True) -> str:
    """Wipe and refill every table. Used by this script and by the server on first start."""
    async with pool.acquire() as conn:
        await conn.execute("TRUNCATE searches, knowledge_gaps, handoffs, leads, calls, flats, projects RESTART IDENTITY CASCADE")
        all_flats = []
        for i, p in enumerate(PROJECTS):
            name, kind, city, locality, _rate, amenities, possession = p[:7]
            desc = f"{name}: {kind}s in {locality}, {city}. Amenities: {', '.join(amenities)}. Possession: {possession}."
            pid = await conn.fetchval(
                """INSERT INTO projects (name, kind, city, locality, amenities, possession, description)
                   VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING id""",
                name, kind, city, locality, amenities, possession, desc,
            )
            all_flats += [(pid, f) for f in make_flats(i, p)]
        print(f"Embedding {len(all_flats)} flats locally (first run downloads the model)...")
        vectors = embed_sync([f["description"] for _, f in all_flats])
        await conn.executemany(
            """INSERT INTO flats (project_id, tower, flat_no, bhk, floor, facing, sqft, price_cr, parking,
                                  status, description, embedding)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12::vector)""",
            [(pid, f["tower"], f["flat_no"], f["bhk"], f["floor"], f["facing"], f["sqft"], f["price_cr"],
              f["parking"], f["status"], f["description"], to_pgvector(v)) for (pid, f), v in zip(all_flats, vectors)],
        )
        if with_history:
            await seed_history(conn)
        available = await conn.fetchval("SELECT count(*) FROM flats WHERE status = 'available'")
    return (f"Seeded {len(PROJECTS)} projects, {len(all_flats)} flats ({available} available)"
            + (", plus demo calls, leads, queue and gaps." if with_history else "."))


async def main() -> None:
    pool = await create_pool(settings.database_url)
    try:
        print(await seed_all(pool, with_history="--no-history" not in sys.argv))
    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
