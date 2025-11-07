import asyncio
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Depends,
    Request,
)
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from utils.models import BookInDB, BookChangeLog
from utils.db import db
from bson.objectid import ObjectId
from pymongo import ASCENDING, DESCENDING
from scheduler.tasks import scheduler, schedule_jobs
from utils.security import get_api_key

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("--- Server Starting Up ---")
    try:
        loop = asyncio.get_running_loop()
        scheduler.configure(event_loop=loop)
        print("Scheduler configured with main event loop.")
    except Exception as e:
        print(f"Error configuring scheduler loop: {e}")

    print("Connecting to database and creating indexes...")
    try:
        await db.create_indexes()
    except Exception as e:
        print(f"Failed to connect to DB on startup: {e}")

    print("Starting and scheduling background jobs...")
    try:
        schedule_jobs()
        scheduler.start()
        print("Scheduler started successfully.")
    except Exception as e:
        print(f"Failed to start scheduler: {e}")

    yield

    print("--- Server Shutting Down ---")
    scheduler.shutdown(wait=False)
    print("Scheduler shut down.")


app = FastAPI(
    title="BookScraper API",
    description="API for accessing crawled book data.",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.get("/books", response_model=List[BookInDB])
@limiter.limit("100/hour")  # Apply rate limit
async def get_books_list(
    request: Request,
    api_key: str = Depends(get_api_key),
    category: Optional[str] = Query(None, description="Filter by category"),
    min_price: Optional[float] = Query(
        None, description="Filter by min price (inclusive)", ge=0
    ),
    max_price: Optional[float] = Query(
        None, description="Filter by max price (inclusive)", ge=0
    ),
    rating: Optional[int] = Query(
        None, description="Filter by exact rating (1-5)", ge=1, le=5
    ),
    sort_by: Optional[str] = Query(
        None, description="Sort by: 'rating', 'price', 'reviews'"
    ),
    sort_order: str = Query("asc", description="Sort order: 'asc' or 'desc'"),
    page: int = Query(1, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
):
    query = {}
    if category:
        query["category"] = category
    if rating:
        query["rating"] = rating
    price_query = {}
    if min_price is not None:
        price_query["$gte"] = min_price
    if max_price is not None:
        price_query["$lte"] = max_price
    if price_query:
        query["price_excl_tax"] = price_query
    sort_field = None
    if sort_by == "rating":
        sort_field = "rating"
    elif sort_by == "price":
        sort_field = "price_excl_tax"
    elif sort_by == "reviews":
        sort_field = "number_of_reviews"
    sort_direction = DESCENDING if sort_order.lower() == "desc" else ASCENDING
    skip_amount = (page - 1) * page_size
    try:
        cursor = db.books.find(query)
        if sort_field:
            cursor = cursor.sort(sort_field, sort_direction)
        cursor = cursor.skip(skip_amount).limit(page_size)
        books = await cursor.to_list(length=page_size)
        return [BookInDB.model_validate(book) for book in books]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failed: {e}")


@app.get("/books/{book_id}", response_model=BookInDB)
@limiter.limit("100/hour")  # Apply rate limit
async def get_book_details(
    book_id: str,
    request: Request,
    api_key: str = Depends(get_api_key),
):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(status_code=400, detail="Invalid ObjectId")
    book = await db.books.find_one({"_id": ObjectId(book_id)})
    if book:
        return BookInDB.model_validate(book)
    raise HTTPException(status_code=404, detail=f"Book with id {book_id} not found")


# --- (get_recent_changes endpoint - DECORATOR ADDED) ---
@app.get("/changes", response_model=List[BookChangeLog])
@limiter.limit("100/hour")  # <-- Apply the rate limit
async def get_recent_changes(
    request: Request,
    api_key: str = Depends(get_api_key),
    limit: int = Query(20, ge=1, le=100),
):
    try:
        cursor = db.changes.find().sort("timestamp", DESCENDING).limit(limit)
        changes = await cursor.to_list(length=limit)
        return [BookChangeLog.model_validate(change) for change in changes]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query failed: {e}")
