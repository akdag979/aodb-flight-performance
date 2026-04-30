#!/usr/bin/env python3
"""
Download a Databricks table to local parquet.
Usage: python3 download.py <catalog.schema.table> [row_limit]
"""

import os
import sys
import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

WORKSPACE = "https://adb-6755374879287600.0.azuredatabricks.net"
TOKEN     = os.environ.get("DATABRICKS_TOKEN", "")


def run_sql(w, warehouse_id, sql):
    resp = w.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=sql,
        wait_timeout="120s",
    )
    if resp.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"Query failed: {resp.status.error}")
    cols = [c.name for c in resp.manifest.schema.columns]
    rows = resp.result.data_array or []
    return pd.DataFrame(rows, columns=cols)


def main():
    if not TOKEN:
        print("ERROR: set DATABRICKS_TOKEN env var"); sys.exit(1)
    if len(sys.argv) < 2:
        print("Usage: python3 download.py <catalog.schema.table> [limit]"); sys.exit(1)

    table   = sys.argv[1]
    limit   = int(sys.argv[2]) if len(sys.argv) > 2 else 500_000
    outfile = f"../data/{table.replace('.', '_')}.parquet"

    print(f"Connecting to {WORKSPACE}...")
    w  = WorkspaceClient(host=WORKSPACE, token=TOKEN)
    wh = list(w.warehouses.list())[0].id
    print(f"Warehouse: {wh}")

    print(f"Downloading {table} (limit {limit:,})...")
    df = run_sql(w, wh, f"SELECT * FROM {table} LIMIT {limit}")
    print(f"  → {len(df):,} rows × {len(df.columns)} cols")
    print(f"  → columns: {list(df.columns)}")

    df.to_parquet(outfile, index=False)
    print(f"  → saved to {outfile}")

    # Also save a 1000-row CSV for quick inspection
    csv_out = outfile.replace(".parquet", "_sample.csv")
    df.head(1000).to_csv(csv_out, index=False)
    print(f"  → sample CSV: {csv_out}")


if __name__ == "__main__":
    main()
