import psycopg
from pymongo import MongoClient

# Database connections
postgres_db = psycopg.connect(
    host="localhost",
    port="5432",
    dbname="assignment_4",
    user="postgres",
    password="admin",
    autocommit=True,
)
pg_cursor = postgres_db.cursor()

mongo_connection = MongoClient("mongodb://localhost:27017")
mongo_db = mongo_connection["assignment_4"]
mongo_collection = mongo_db["transactions"]


def get_pg_columns():
    pg_cursor.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'transactions'
        ORDER BY ordinal_position;
    """)
    return [row[0] for row in pg_cursor.fetchall()]


def search_pg(tx_id):
    pg_cursor.execute(
        "SELECT * FROM transactions WHERE CAST(transaction_id AS TEXT) = %s;",
        (tx_id,),
    )
    return pg_cursor.fetchall()


def search_mongo(tx_id):
    query = {"$or": [{"Transaction_ID": tx_id}, {"transaction_id": tx_id}]}
    return list(mongo_collection.find(query))


def search_menu():
    tx_id = input("Enter Transaction ID (or leave blank to show first 5): ").strip()
    print("\n1) Search PostgreSQL only")
    print("2) Search MongoDB only")
    print("3) Search Both")
    choice = input("Choose search scope: ").strip()

    if choice in ("1", "3"):
        print("\n--- PostgreSQL ---")
        if tx_id:
            rows = search_pg(tx_id)
        else:
            pg_cursor.execute("SELECT * FROM transactions LIMIT 5;")
            rows = pg_cursor.fetchall()
        for r in rows:
            print(r)
        if not rows:
            print("No matching records in PostgreSQL.")

    if choice in ("2", "3"):
        print("\n--- MongoDB ---")
        if tx_id:
            docs = search_mongo(tx_id)
        else:
            docs = list(mongo_collection.find().limit(5))
        for d in docs:
            print(d)
        if not docs:
            print("No matching records in MongoDB.")


def replicate_pg_to_mongo(tx_id, field, new_value):
    """Replicates an updated field from PostgreSQL to MongoDB if the record exists there."""
    mongo_query = {"$or": [{"Transaction_ID": tx_id}, {"transaction_id": tx_id}]}
    existing = mongo_collection.find_one(mongo_query)
    if existing:
        target_key = "Transaction_ID" if "Transaction_ID" in existing else "transaction_id"
        mongo_field = field
        for k in existing.keys():
            if k.lower() == field.lower():
                mongo_field = k
                break
        mongo_collection.update_one({target_key: tx_id}, {"$set": {mongo_field: new_value}})
        print(f"[Replication] Synced '{mongo_field}' -> '{new_value}' to MongoDB for {tx_id}.")
    else:
        print(f"[Replication] {tx_id} not in MongoDB; no cross-DB replication needed.")


def replicate_mongo_to_pg(tx_id, field, new_value):
    """Replicates an updated field from MongoDB to PostgreSQL if the record exists there."""
    pg_cols = get_pg_columns()
    matched_col = next((c for c in pg_cols if c.lower() == field.lower()), None)
    if not matched_col:
        print(f"[Replication] Column '{field}' not found in PostgreSQL; skipped.")
        return

    pg_cursor.execute(
        "SELECT 1 FROM transactions WHERE CAST(transaction_id AS TEXT) = %s;",
        (tx_id,),
    )
    if pg_cursor.fetchone():
        pg_cursor.execute(
            f"UPDATE transactions SET {matched_col} = %s WHERE CAST(transaction_id AS TEXT) = %s;",
            (new_value, tx_id),
        )
        print(f"[Replication] Synced '{matched_col}' -> '{new_value}' to PostgreSQL for {tx_id}.")
    else:
        print(f"[Replication] {tx_id} not in PostgreSQL; no cross-DB replication needed.")


def modify_and_replicate():
    tx_id = input("Enter Transaction ID to modify: ").strip()
    if not tx_id:
        print("Transaction ID is required.")
        return

    print("Modify starting from:")
    print("1) PostgreSQL (and replicate to MongoDB if present)")
    print("2) MongoDB (and replicate to PostgreSQL if present)")
    source = input("Choose source DB: ").strip()

    field = input("Enter field/column name to update: ").strip()
    new_value = input("Enter new value: ").strip()

    if source == "1":
        pg_cols = get_pg_columns()
        col = next((c for c in pg_cols if c.lower() == field.lower()), None)
        if not col:
            print(f"Column '{field}' does not exist in PostgreSQL.")
            return
        pg_cursor.execute(
            f"UPDATE transactions SET {col} = %s WHERE CAST(transaction_id AS TEXT) = %s;",
            (new_value, tx_id),
        )
        print(f"Updated PostgreSQL ({pg_cursor.rowcount} row(s)).")
        if pg_cursor.rowcount > 0:
            replicate_pg_to_mongo(tx_id, col, new_value)

    elif source == "2":
        query = {"$or": [{"Transaction_ID": tx_id}, {"transaction_id": tx_id}]}
        doc = mongo_collection.find_one(query)
        if not doc:
            print("Transaction ID not found in MongoDB.")
            return
        mongo_field = next((k for k in doc.keys() if k.lower() == field.lower()), field)
        res = mongo_collection.update_one({"_id": doc["_id"]}, {"$set": {mongo_field: new_value}})
        print(f"Updated MongoDB ({res.modified_count} document(s) modified).")
        replicate_mongo_to_pg(tx_id, mongo_field, new_value)

    else:
        print("Invalid source option.")


def main_menu():
    print("\n=== Transaction System ===")
    print("1) Search data (PG / Mongo / Both)")
    print("2) Modify data & replicate")
    print("0) Quit")


def main():
    try:
        while True:
            main_menu()
            choice = input("What would you like to do? ").strip()
            if choice == "1":
                search_menu()
            elif choice == "2":
                modify_and_replicate()
            elif choice == "0":
                break
            else:
                print("Not a valid option.")
    finally:
        pg_cursor.close()
        postgres_db.close()
        mongo_connection.close()


if __name__ == "__main__":
    main()