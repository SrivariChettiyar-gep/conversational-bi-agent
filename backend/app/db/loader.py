"""CSV → DuckDB loader. Run once to create the persistent database."""

from __future__ import annotations

from pathlib import Path

import duckdb
from loguru import logger


def init_database(db_path: str, data_dir: str) -> None:
    """Load all 6 Instacart CSVs into a persistent DuckDB database.

    Skips if the database file already exists.
    """
    db_file = Path(db_path)
    if db_file.exists():
        logger.info("Database already exists at {}, skipping init", db_path)
        return

    db_file.parent.mkdir(parents=True, exist_ok=True)
    data = Path(data_dir)

    logger.info("Creating DuckDB database at {}", db_path)
    conn = duckdb.connect(str(db_file))

    try:
        # -- departments --
        conn.execute(f"""
            CREATE TABLE departments AS
            SELECT department_id::UTINYINT AS department_id,
                   department AS department_name
            FROM read_csv_auto('{data / "departments.csv"}')
        """)
        count = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
        logger.info("Loaded departments: {:,} rows", count)

        conn.execute(
            "COMMENT ON TABLE departments IS "
            "'Product departments (top-level category). 21 departments total.'"
        )

        # -- aisles --
        conn.execute(f"""
            CREATE TABLE aisles AS
            SELECT aisle_id::UTINYINT AS aisle_id,
                   aisle AS aisle_name
            FROM read_csv_auto('{data / "aisles.csv"}')
        """)
        count = conn.execute("SELECT COUNT(*) FROM aisles").fetchone()[0]
        logger.info("Loaded aisles: {:,} rows", count)

        conn.execute(
            "COMMENT ON TABLE aisles IS "
            "'Product aisles (mid-level category). Each aisle belongs to one department.'"
        )

        # -- products --
        conn.execute(f"""
            CREATE TABLE products AS
            SELECT product_id::UINTEGER AS product_id,
                   product_name,
                   aisle_id::UTINYINT AS aisle_id,
                   department_id::UTINYINT AS department_id
            FROM read_csv_auto('{data / "products.csv"}')
        """)
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        logger.info("Loaded products: {:,} rows", count)

        conn.execute(
            "COMMENT ON TABLE products IS "
            "'Product catalog. FK: aisle_id→aisles, department_id→departments.'"
        )

        # -- orders --
        conn.execute(f"""
            CREATE TABLE orders AS
            SELECT order_id::UINTEGER AS order_id,
                   user_id::UINTEGER AS user_id,
                   eval_set,
                   order_number::USMALLINT AS order_number,
                   order_dow::UTINYINT AS order_dow,
                   order_hour_of_day::UTINYINT AS order_hour_of_day,
                   days_since_prior_order::FLOAT AS days_since_prior_order
            FROM read_csv_auto('{data / "orders.csv"}')
        """)
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        logger.info("Loaded orders: {:,} rows", count)

        conn.execute(
            "COMMENT ON TABLE orders IS "
            "'All user orders. order_dow: 0=Sun..6=Sat. "
            "days_since_prior_order is NULL for first orders (order_number=1). "
            "eval_set=test orders have NO product data.'"
        )

        # -- order_products (UNION of prior + train, sorted by order_id) --
        conn.execute(f"""
            CREATE TABLE order_products AS
            SELECT order_id::UINTEGER AS order_id,
                   product_id::UINTEGER AS product_id,
                   add_to_cart_order::USMALLINT AS add_to_cart_order,
                   reordered::BOOLEAN AS reordered
            FROM (
                SELECT * FROM read_csv_auto('{data / "order_products__prior.csv"}')
                UNION ALL
                SELECT * FROM read_csv_auto('{data / "order_products__train.csv"}')
            )
            ORDER BY order_id
        """)
        count = conn.execute("SELECT COUNT(*) FROM order_products").fetchone()[0]
        logger.info("Loaded order_products (prior + train): {:,} rows", count)

        conn.execute(
            "COMMENT ON TABLE order_products IS "
            "'Items in each order (combined prior+train). "
            "FK: order_id→orders, product_id→products. "
            "reordered=true if user ordered this product before.'"
        )

        # -- Denormalized view --
        conn.execute("""
            CREATE VIEW v_order_products_full AS
            SELECT o.order_id, o.user_id, o.eval_set, o.order_number,
                   o.order_dow, o.order_hour_of_day, o.days_since_prior_order,
                   op.product_id, op.add_to_cart_order, op.reordered,
                   p.product_name, a.aisle_name, d.department_name
            FROM order_products op
            JOIN orders o ON op.order_id = o.order_id
            JOIN products p ON op.product_id = p.product_id
            JOIN aisles a ON p.aisle_id = a.aisle_id
            JOIN departments d ON p.department_id = d.department_id
        """)
        logger.info("Created view v_order_products_full")

        logger.info("Database initialization complete!")

    finally:
        conn.close()


if __name__ == "__main__":
    from app.config import settings

    init_database(settings.db_path, settings.data_dir)
