"""Add the Slice 2 tables without changing existing accounts or carts."""

from backend.database import checkouts, database, metadata, orders, usage

if __name__ == "__main__":
    with database().begin() as conn:
        metadata.create_all(conn, tables=[checkouts, orders, usage], checkfirst=True)
    print("Checkout, order and usage tables ready")
