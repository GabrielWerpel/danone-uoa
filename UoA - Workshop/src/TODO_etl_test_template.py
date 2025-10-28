# ============================================================
# ETL for Can Weight Report CSV to SQL Server (Final Stable Version)
# Fix: guarantee valid CanID before inserting
# ============================================================

import pandas as pd
import pyodbc
import os
import logging
from dotenv import load_dotenv

# ---------------------- Logging setup ----------------------
logging.basicConfig(
    filename="std.log",
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.DEBUG
)
logger = logging.getLogger()
logger.addHandler(logging.StreamHandler())

# ---------------------- Load environment ----------------------
here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
env_path = os.path.join(here, ".env")
load_dotenv(dotenv_path=env_path)
logger.info(f"Loaded .env from: {env_path}")

# Verify environment variables
env_vars = {
    "DB_SERVER": os.getenv("DB_SERVER"),
    "DB_NAME": os.getenv("DB_NAME"),
    "DB_USER": os.getenv("DB_USER"),
    "DB_PASSWORD": os.getenv("DB_PASSWORD"),
    "DB_DRIVER": os.getenv("DB_DRIVER"),
}
if any(v is None for v in env_vars.values()):
    raise ValueError("❌ Missing one or more DB environment variables. Check your .env file.")
logger.info(env_vars)

# ---------------------- SQL Connection ----------------------
conn_str = (
    f"DRIVER={{{env_vars['DB_DRIVER']}}};"
    f"SERVER={env_vars['DB_SERVER']};"
    f"DATABASE={env_vars['DB_NAME']};"
    f"UID={env_vars['DB_USER']};PWD={env_vars['DB_PASSWORD']};"
    "TrustServerCertificate=yes;"
)
cnxn = pyodbc.connect(conn_str)
cnxn.autocommit = True
cursor = cnxn.cursor()
logger.info("✅ Connected to SQL Server")

# ---------------------- Read CSV ----------------------
csv_path = os.path.join(here, "DATA_101549999 Can Weight Report.csv")
logger.info(f"Reading CSV file: {csv_path}")
df = pd.read_csv(csv_path)
logger.info(f"Loaded {len(df)} rows from CSV.")
df = df.dropna(subset=["USER", "FORMULATION"], how="all")

# Combine DATE + TIME into UTC timestamp
if "DATE" in df.columns and "TIME" in df.columns:
    dt = pd.to_datetime(df["DATE"].astype(str) + " " + df["TIME"].astype(str),
                        errors="coerce", dayfirst=True)
    dt_nz = dt.dt.tz_localize("Pacific/Auckland", ambiguous="NaT", nonexistent="NaT")
    df["MeasuredAtUTC"] = dt_nz.dt.tz_convert("UTC").dt.tz_localize(None)
else:
    df["MeasuredAtUTC"] = pd.NaT

# ---------------------- Helper Functions ----------------------
def get_or_insert_can(line_name):
    cursor.execute("SELECT CanID FROM Can WHERE LineName = ?", line_name)
    row = cursor.fetchone()
    if row:
        return row[0]
    cursor.execute("INSERT INTO Can (LineName) VALUES (?)", line_name)
    cursor.execute("SELECT SCOPE_IDENTITY()")
    new_id = cursor.fetchone()[0]
    logger.info(f"Inserted new Can '{line_name}' with ID={new_id}")
    return new_id

def get_or_insert_product(product_name, product_code=None):
    if not product_name:
        return None
    cursor.execute("SELECT ProductID FROM Product WHERE ProductName = ?", product_name)
    row = cursor.fetchone()
    if row:
        return row[0]
    cursor.execute("INSERT INTO Product (ProductName, ProductCode) VALUES (?, ?)", product_name, product_code)
    cursor.execute("SELECT SCOPE_IDENTITY()")
    return cursor.fetchone()[0]

def get_or_insert_operator(operator_name):
    if not operator_name:
        return None
    cursor.execute("SELECT OperatorID FROM Operator WHERE OperatorName = ?", operator_name)
    row = cursor.fetchone()
    if row:
        return row[0]
    cursor.execute("INSERT INTO Operator (OperatorName) VALUES (?)", operator_name)
    cursor.execute("SELECT SCOPE_IDENTITY()")
    return cursor.fetchone()[0]

# ---------------------- Guarantee default Can ----------------------
try:
    default_can_id = get_or_insert_can("Mountain Line")
    logger.info(f"✅ Using CanID={default_can_id} for 'Mountain Line'")
except Exception as e:
    raise RuntimeError(f"❌ Failed to create or fetch 'Mountain Line': {e}")

# ---------------------- ETL Loop ----------------------
rows_ok, rows_skipped = 0, 0

for idx, row in df.iterrows():
    try:
        can_id = default_can_id  # guaranteed non-null CanID
        product_name = str(row.get("FORMULATION", "")).strip()
        product_code = str(row.get("SKU", "")).strip() if "SKU" in df.columns else None
        product_id = get_or_insert_product(product_name, product_code)

        operator_name = str(row.get("USER", "")).strip()
        operator_id = get_or_insert_operator(operator_name)

        dt = row.get("MeasuredAtUTC", None)
        prod_order = row.get("PRODUCTION ORDER NUMBER", None)
        denom = row.get("DENOMINATION", None)
        tare = row.get("AVERAGE TARE WEIGHT", None)
        net = row.get("CAN NET WEIGHT", None) or row.get("NET WEIGHT", None)

        if not product_name or not operator_name:
            rows_skipped += 1
            continue

        cursor.execute(
            """
            INSERT INTO WeightMeasurement (
                MeasuredAtUTC, ProductionOrder, Denomination,
                TareWeight, NetWeight, CanID, ProductID, OperatorID
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            dt, prod_order, denom, tare, net, can_id, product_id, operator_id
        )
        rows_ok += 1
        if rows_ok % 200 == 0:
            logger.info(f"{rows_ok} rows inserted...")

    except Exception as e:
        rows_skipped += 1
        logger.warning(f"⚠️ Failed row {idx + 1}: {e}")

logger.info(f"✅ Done. Inserted: {rows_ok} | Skipped: {rows_skipped}")
cnxn.close()
