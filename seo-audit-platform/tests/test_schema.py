from app.storage.database import Database
from app.storage.schema import DatabaseSchema

db = Database()

schema = DatabaseSchema(db)

schema.create_tables()

db.close()

print()

print("Schema created successfully.")