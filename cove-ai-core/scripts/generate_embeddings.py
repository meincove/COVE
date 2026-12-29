"""
Build the product search index: python scripts/generate_embeddings.py

Reads the catalogue, embeds every product and upserts it into ai_core.docs. Safe to
run again. Uses the same EMBED_MODEL as live queries, because vectors from two
different models cannot be compared. Exits non-zero if anything fails.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncpg
from dotenv import load_dotenv
from pgvector.asyncpg import register_vector

load_dotenv()

from app.core.config import EMBED_MODEL
from app.providers.embedding import embed_texts
from app.vector.backend_loader import (
    fetch_all_products,
    get_product_metadata,
    transform_for_embedding,
)

BATCH_SIZE = 100

UPSERT = """
    INSERT INTO ai_core.docs (id, kind, title, text, url, meta, embedding)
    VALUES ($1, 'product', $2, $3, $4, $5::jsonb, $6)
    ON CONFLICT (id) DO UPDATE SET
        title = EXCLUDED.title, text = EXCLUDED.text, url = EXCLUDED.url,
        meta = EXCLUDED.meta, embedding = EXCLUDED.embedding
"""


async def main() -> None:
    dsn = os.getenv("PG_DSN") or os.getenv("DATABASE_URL")
    if not dsn:
        sys.exit("Set PG_DSN or DATABASE_URL")

    products = await fetch_all_products()
    print(f"Indexing {len(products)} products with {EMBED_MODEL}")
    conn = await asyncpg.connect(dsn)
    try:
        await register_vector(conn)
        for start in range(0, len(products), BATCH_SIZE):
            batch = products[start:start + BATCH_SIZE]
            texts = [transform_for_embedding(p) for p in batch]
            vectors = await embed_texts(texts)
            if len(vectors) != len(batch):
                sys.exit(f"Provider returned {len(vectors)} vectors for {len(batch)} texts")
            rows = []
            for product, text, vector in zip(batch, texts, vectors):
                meta = get_product_metadata(product)
                rows.append((meta["variant_id"], meta["name"], text, meta["url"], json.dumps(meta), vector))
            await conn.executemany(UPSERT, rows)
            print(f"  {start + len(batch)}/{len(products)}")
        count = await conn.fetchval(
            "SELECT count(*) FROM ai_core.docs WHERE kind = 'product' AND embedding IS NOT NULL"
        )
        print(f"Done: {count} product embeddings in the index")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
