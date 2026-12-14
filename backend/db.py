import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row


# backend/.env holds DATABASE_URL. A missing file is fine; we fall back to the local database.
load_dotenv(Path(__file__).resolve().parent / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "dbname=clearwater")


def _connect():
    """Open one database connection. The caller commits and closes it."""
    return psycopg.connect(DATABASE_URL)


def _qty_for_json(qty):
    """NUMERIC comes back as Decimal. A whole number should stay an int, matching a fresh quote."""
    as_float = float(qty)
    if as_float.is_integer():
        return int(as_float)
    return as_float


def ensure_schema():
    """Add columns introduced after the first schema, without dropping saved quotes."""
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("ALTER TABLE quotes ADD COLUMN IF NOT EXISTS event_date DATE")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def save_quote(req, result) -> int:
    """Insert the quote and its line items together. One commit, so a failure saves neither."""
    conn = _connect()
    try:
        with conn.cursor() as cur:
            # RETURNING id lets us attach line items without a second lookup.
            cur.execute(
                """
                INSERT INTO quotes (client_name, event_date, headcount, equipment_cost, labor_cost, total_cost)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    req.client_name,
                    req.event_date,
                    req.headcount,
                    result["equipment_cost"],
                    result["labor_cost"],
                    result["total_cost"],
                ),
            )
            quote_id = cur.fetchone()[0]

            for line in result["line_items"]:
                cur.execute(
                    """
                    INSERT INTO quote_line_items (quote_id, item, qty, cost)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (quote_id, line["item"], line["qty"], line["cost"]),
                )
        conn.commit()
        return quote_id
    except Exception:
        # Roll back the quote too if a line item insert failed.
        conn.rollback()
        raise
    finally:
        conn.close()


def list_quotes():
    """Newest quotes first. Line items are not included; the list screen only needs the header."""
    conn = _connect()
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM quotes ORDER BY created_at DESC")
            return cur.fetchall()
    finally:
        conn.close()


def get_quote(quote_id: int):
    """One quote plus the line items saved with it. None if that id does not exist."""
    conn = _connect()
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM quotes WHERE id = %s", (quote_id,))
            quote = cur.fetchone()
            if quote is None:
                return None

            # id order matches the order pricing.py appended the rows.
            cur.execute(
                """
                SELECT item, qty, cost
                FROM quote_line_items
                WHERE quote_id = %s
                ORDER BY id
                """,
                (quote_id,),
            )
            lines = []
            for row in cur.fetchall():
                lines.append({
                    "item": row["item"],
                    "qty": _qty_for_json(row["qty"]),
                    "cost": row["cost"],
                })
            quote["line_items"] = lines
            return quote
    finally:
        conn.close()


def delete_quote(quote_id: int) -> bool:
    """Delete the quote. Its line items go with it. False if that id does not exist."""
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM quotes WHERE id = %s", (quote_id,))
            deleted = cur.rowcount == 1
        conn.commit()
        return deleted
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_status(quote_id: int, status: str):
    """Set status and return the row. None if that id does not exist."""
    conn = _connect()
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                UPDATE quotes
                SET status = %s
                WHERE id = %s
                RETURNING *
                """,
                (status, quote_id),
            )
            row = cur.fetchone()
        conn.commit()
        return row
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
