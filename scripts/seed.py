"""Load the original v1 archive without extracting it or executing its contents."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from sqlalchemy.dialects.postgresql import insert

from backend.database import database, dishes, metadata, restaurants

SHA256 = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"


def seed(path: Path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected archive. Review fixture changes before importing.")
    with ZipFile(path) as archive, database().begin() as conn:
        metadata.create_all(conn)
        for table, expected in [(restaurants, 120), (dishes, 3000)]:
            rows = json.loads(archive.read(f"twiggy_genie_v1/{table.name}.json"))
            if len(rows) != expected or len({r["id"] for r in rows}) != expected:
                raise ValueError(f"Unexpected {table.name} count")
            # Project only trusted schema fields. Descriptions never enter the database.
            values = [{col.name: row[col.name] for col in table.c} for row in rows]
            stmt = insert(table)
            updates = {
                c.name: stmt.excluded[c.name] for c in table.c if not c.primary_key
            }
            conn.execute(
                stmt.on_conflict_do_update(index_elements=["id"], set_=updates), values
            )
            print(f"Validated {len(rows)} {table.name}")
    print("Catalogue committed")


if __name__ == "__main__":
    seed(Path(sys.argv[1]))
