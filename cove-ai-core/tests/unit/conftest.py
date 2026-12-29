import os

# app.vector.store refuses to import without a DSN. Unit tests never connect to it.
os.environ.setdefault("PG_DSN", "postgresql://unit:test@127.0.0.1:1/none")
