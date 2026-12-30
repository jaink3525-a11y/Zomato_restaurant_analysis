
import duckdb
from pathlib import Path

# Get the project folder location
BASE_DIR = Path(__file__).resolve().parent

# Create a database connection
con = duckdb.connect(str(BASE_DIR / "zomato.db"))
csv_path = BASE_DIR / "data" / "zomato_utf8.csv"

con.execute("""
    CREATE OR REPLACE TABLE zomato AS
    SELECT *
    FROM read_csv_auto(?)
""", [str(csv_path)])


# Function to execute SQL queries
def run_query(sql):
    return con.execute(sql).df()
