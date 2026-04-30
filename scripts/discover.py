#!/usr/bin/env python3
"""
Databricks discovery script.
Connects to workspace, lists catalogs/schemas/tables, previews data.
Usage: python3 discover.py
"""

import os
import sys
import json
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

WORKSPACE = "https://adb-6755374879287600.0.azuredatabricks.net"
TOKEN     = os.environ.get("DATABRICKS_TOKEN", "")

if not TOKEN:
    print("ERROR: set DATABRICKS_TOKEN env var first")
    sys.exit(1)


def run_sql(w: WorkspaceClient, warehouse_id: str, sql: str, max_rows: int = 50):
    """Execute SQL and return list of dicts."""
    resp = w.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=sql,
        wait_timeout="30s",
    )
    if resp.status.state != StatementState.SUCCEEDED:
        print(f"  ✗ query failed: {resp.status.error}")
        return []
    if not resp.result or not resp.result.data_array:
        return []
    cols = [c.name for c in resp.manifest.schema.columns]
    return [dict(zip(cols, row)) for row in (resp.result.data_array or [])[:max_rows]]


def main():
    print(f"\n{'='*60}")
    print(f"Connecting to: {WORKSPACE}")
    print(f"{'='*60}\n")

    w = WorkspaceClient(host=WORKSPACE, token=TOKEN, auth_type="pat")

    # ── 1. List SQL Warehouses ───────────────────────────────────────
    print("[ SQL Warehouses ]")
    warehouses = list(w.warehouses.list())
    if not warehouses:
        print("  No SQL warehouses found — need one to run queries")
        return
    for wh in warehouses:
        print(f"  {wh.id}  {wh.name}  state={wh.state.value}  size={wh.cluster_size}")

    # Pick the first running/stopped warehouse
    wh_id = warehouses[0].id
    print(f"\n  → Using warehouse: {wh_id}\n")

    # ── 2. List Catalogs ─────────────────────────────────────────────
    print("[ Catalogs ]")
    rows = run_sql(w, wh_id, "SHOW CATALOGS")
    catalogs = [r.get("catalog", r.get("databaseName", "")) for r in rows]
    for c in catalogs:
        print(f"  {c}")

    # ── 3. For each catalog: list schemas ────────────────────────────
    print("\n[ Schemas per catalog ]")
    all_tables = []
    for cat in catalogs[:5]:  # cap at 5 to avoid noise
        try:
            schemas = run_sql(w, wh_id, f"SHOW SCHEMAS IN `{cat}`")
            schema_names = [s.get("databaseName", s.get("namespace", "")) for s in schemas]
            for schema in schema_names[:10]:
                try:
                    tables = run_sql(w, wh_id, f"SHOW TABLES IN `{cat}`.`{schema}`")
                    for t in tables:
                        tname = t.get("tableName", "")
                        if tname:
                            all_tables.append(f"{cat}.{schema}.{tname}")
                            print(f"  {cat}.{schema}.{tname}")
                except Exception:
                    pass
        except Exception as e:
            print(f"  {cat}: {e}")

    # ── 4. Save table list ───────────────────────────────────────────
    out = {"warehouse_id": wh_id, "workspace": WORKSPACE, "tables": all_tables}
    with open("../data/discovered_tables.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n  → Saved {len(all_tables)} tables to data/discovered_tables.json")

    # ── 5. Preview any table with "flight" or "aodb" in the name ────
    flight_tables = [t for t in all_tables
                     if any(k in t.lower() for k in ("flight", "aodb", "departure", "performance"))]
    if flight_tables:
        print(f"\n[ AODB / Flight tables found: {len(flight_tables)} ]")
        for t in flight_tables:
            print(f"  {t}")
        print(f"\n[ Preview: {flight_tables[0]} (10 rows) ]")
        rows = run_sql(w, wh_id, f"SELECT * FROM {flight_tables[0]} LIMIT 10")
        for r in rows:
            print(f"  {r}")
    else:
        print("\n  No flight/AODB tables found in top-level search.")
        print("  → Check discovered_tables.json for full list, then re-run with a specific table.")


if __name__ == "__main__":
    main()
