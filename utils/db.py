import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING
from datetime import datetime, timezone

from .models import Book, BookChangeLog

# --- Database Connection ---
load_dotenv()
MONGO_CONNECTION_STRING = os.getenv("MONGO_CONNECTION_STRING")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME")

if not MONGO_CONNECTION_STRING or not MONGO_DB_NAME:
    raise ValueError("MONGO_CONNECTION_STRING and MONGO_DB_NAME must be set in .env")


class Database:
    def __init__(self):
        print("Initializing database connection...")
        try:
            self.client = AsyncIOMotorClient(MONGO_CONNECTION_STRING)
            self.db = self.client[MONGO_DB_NAME]
            self.books = self.db["books"]  # The 'books' collection
            self.changes = self.db["change_log"]  # The 'change_log' collection
            print("Database connection successful.")
        except Exception as e:
            print(f"Failed to connect to MongoDB: {e}")
            raise

    async def create_indexes(self):
        """Creates indexes for both books and the change log."""
        print("Creating database indexes...")
        await self.books.create_index([("source_url", ASCENDING)], unique=True)
        await self.changes.create_index([("timestamp", DESCENDING)])
        print("Indexes created.")

    async def process_crawled_book(self, book: Book) -> str:
        """
        Processes a single crawled book, checking for changes and logging.
        """

        book_dict = book.model_dump(mode="json", by_alias=True)

        query = {"source_url": book_dict["source_url"]}

        try:
            existing_book = await self.books.find_one(query)

            if not existing_book:
                print(f"  [NEW] {book.name}")
                book_dict["created_at"] = datetime.now(timezone.utc)
                await self.books.insert_one(book_dict)

                # Log this change
                await self.log_change(book, "new", {"message": "New book added"})
                return "new"

            old_fingerprint = existing_book.get("data_fingerprint")
            new_fingerprint = book_dict.get("data_fingerprint")

            if old_fingerprint != new_fingerprint:
                print(f"  [UPDATE] {book.name}")

                changes = self.find_diff(existing_book, book_dict)

                book_dict["updated_at"] = datetime.now(timezone.utc)

                await self.books.update_one(query, {"$set": book_dict})

                await self.log_change(book, "update", changes)
                return "updated"

            return "unchanged"

        except Exception as e:
            print(f"Error processing book {book.name}: {e}")
            return "error"

    async def log_change(self, book: Book, change_type: str, details: dict):
        """Saves an entry to the 'change_log' collection."""
        log_entry = BookChangeLog(
            type=change_type,
            book_source_url=book.source_url,
            book_name=book.name,
            details=details,
        )
        await self.changes.insert_one(log_entry.model_dump(mode="json", by_alias=True))

    def find_diff(self, old: dict, new: dict) -> dict:
        """Helper to find what fields changed."""
        fields_to_check = ["price_excl_tax", "availability", "number_of_reviews"]
        diffs = {}
        for field in fields_to_check:
            if old.get(field) != new.get(field):
                diffs[field] = {"old": old.get(field), "new": new.get(field)}
        return diffs


db = Database()
