from django.db import migrations

# ai_core.docs is keyed by catalogue variant ID ("COVE-T-0000"), but 0003 created the
# column as uuid, so loading the search index failed on every new database. Databases
# patched by hand with scripts/fix_table_schema.py already have text IDs and are left alone.
#
# docs_idx is dropped because it is an L2 index while every query orders by cosine
# distance (<=>), so Postgres could never use it. It is not replaced: at ~2,000 rows an
# exact scan takes milliseconds, and an approximate index combined with filters (type,
# price, gender) can return fewer matches than exist. Add an HNSW vector_cosine_ops
# index when the catalogue is large enough for the scan to show up in latency.
FORWARDS = """
do $$
begin
  if (select data_type from information_schema.columns
      where table_schema = 'ai_core' and table_name = 'docs' and column_name = 'id') = 'uuid' then
    alter table ai_core.docs alter column id drop default;
    alter table ai_core.docs alter column id type text using id::text;
    alter table ai_core.docs alter column id set default gen_random_uuid()::text;
  end if;
end $$;
drop index if exists ai_core.docs_idx;
"""


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(FORWARDS)


class Migration(migrations.Migration):
    dependencies = [("tools", "0003_ai_core_vector")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
