import os
import psycopg
from pathlib import Path

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute("""CREATE TABLE IF NOT EXISTS maritime_demo_history(
       departure date, ship int, route int, od int, origin text, destination text,
       month int, weekday int, lead int, log_rate double precision,
       index_level double precision, price numeric, requests int, cancelled int,
       PRIMARY KEY (departure,od,lead))""")
    conn.execute("CREATE TEMP TABLE incoming (LIKE maritime_demo_history)")
    with conn.cursor().copy(
        "COPY incoming FROM STDIN WITH (FORMAT CSV, HEADER TRUE)"
    ) as cp:
        cp.write((Path(__file__).parent / "data/history.csv").read_bytes())
    conn.execute(
        "INSERT INTO maritime_demo_history SELECT * FROM incoming ON CONFLICT DO NOTHING"
    )
    print(
        conn.execute(
            "SELECT count(*),count(distinct ship) FROM maritime_demo_history"
        ).fetchone()
    )
