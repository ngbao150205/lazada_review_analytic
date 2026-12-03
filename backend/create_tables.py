"""Create the current schema and apply the same migrations as backend startup."""
from database.init_db import init_db


if __name__ == "__main__":
    print("Initializing database schema...")
    init_db()
    print("Database schema initialized successfully.")
