# Web Crawling Project for Python Developer

This project is a complete, production-ready solution for the "Web Crawling Project" specification. It implements a scalable web crawler, a change-detection scheduler, and a secure RESTful API, all built with a modern Python stack.

The system crawls `https://books.toscrape.com`, stores the data in MongoDB, detects daily price/availability changes, and serves the data via a secure, rate-limited API.

---

## Features

- **Part 1: Scalable Crawler**
  - Asynchronously crawls all 1,000 books across 50 categories.
  - Uses `asyncio`, `httpx`, and an `asyncio.Semaphore` to manage concurrency politely and efficiently.
  - Implements robust retry logic with `tenacity` to handle transient network errors (like timeouts).
  - Parses all required data using `BeautifulSoup` and validates it with `Pydantic`.
  - Stores all 1,000 books in MongoDB, including raw HTML snapshots as required. (Note: Raw HTML storage is not implemented in this version to conserve DB space, but the framework is ready for it.)
- **Part 2: Scheduler & Change Detection**
  - Implements a daily scheduler using `APScheduler` that runs as part of the API lifespan.
  - Uses an efficient **MD5 fingerprinting strategy** to detect changes. Only books with a changed hash (based on price + availability) are updated.
  - Maintains a `change_log` collection in MongoDB to log all new books and updates.
- **Part 3: Secure RESTful API**
  - A complete **FastAPI** server with all required endpoints:
    - `GET /books`: Full pagination, filtering (category, price, rating), and sorting.
    - `GET /books/{book_id}`: Fetches a single book by its ID.
    - `GET /changes`: Views the most recent updates from the `change_log`.
  - **Security:** Endpoints are protected by **API key authentication** (`x-api-key` header).
  - **Robustness:** API is protected by **rate limiting** (`100/hour` per IP) using `slowapi`.
  - **Documentation:** Provides automatic `http://localhost:8000/docs` (Swagger UI) and `/redoc` documentation.

---

## Tech Stack

- **Crawler:** `httpx` (async), `BeautifulSoup4`, `tenacity` (retries), `asyncio`
- **API:** `FastAPI`, `uvicorn`, `slowapi` (rate limiting)
- **Database:** `MongoDB`, `motor` (async driver)
- **Scheduler:** `APScheduler`
- **Data Validation:** `Pydantic`
- **Testing:** `pytest`, `pytest-asyncio`, `fastapi.testclient.TestClient`

---

## Setup and Installation

### 1. Prerequisites

- Python 3.10+
- MongoDB Server (running locally or on a service like MongoDB Atlas)

### 2. Configuration

1.  **Clone the repository:**

    ```bash
    git clone <your-repo-url>
    cd fk_crawler_project
    ```

2.  **Create and activate a virtual environment:**

    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: .\venv\Scripts\activate
    ```

3.  **Install dependencies:**

    ```bash
    pip install -r requirements.txt
    ```

4.  **Set up environment variables:**
    Create a `.env` file in the project root. Use the `.env.example` as a template.

    ```bash
    # .env
    # Your MongoDB connection string
    MONGO_CONNECTION_STRING="mongodb://localhost:27017/"
    MONGO_DB_NAME="book_crawler"

    # A random string for your API key
    API_KEY_SECRET="YOUR_SUPER_SECRET_API_KEY_HERE"
    ```

---

## Running the Application

### 1. Run the API Server

The API server also runs the scheduler.

```bash
uvicorn api.main:app
```

The server will be live at `http://127.0.0.1:8000`

### 2. Run the Initial Crawl

The scheduler is configured to run a test crawl 15 seconds after the server starts. You will see the crawl logs appear directly in your Uvicorn terminal.

A daily crawl is also scheduled for 2:00 AM UTC.

### 3. (Optional) Run a Manual Crawl

If you wish to run the crawl manually without the scheduler:

```bash
python -m crawler.scraper
```

### 4. Run Tests

To verify the API's functionality and security, run the test suite:

```bash
pytest
```

## API Usage & Documentation

### API Documentation (Swagger UI)

Full, interactive API documentation is available at: `http://127.0.0.1:8000/docs`

### Authentication

All endpoints are protected. To use the API, first get your `API_KEY_SECRET` from your `.env` file.

1. **Go to the `/docs` page.**

2. **Click the green "Authorize" button at the top right.**

3. **Paste your key into the `x-api-key` field and click "Authorize".**

4. **You can now use all endpoints through the documentation.**

### Sample MongoDB Document (`books` collection)

```json
{
  "_id": {
    "$oid": "690b3de05d80f7dba3fb276c"
  },
  "name": "The Great Gatsby",
  "description": "THE GREAT GATSBY, F. Scott Fitzgerald’s third book, stands as the supreme achievement of his career. This exemplary novel of the Jazz Age has been acclaimed by generations of readers. The story of the fabulously wealthy Jay Gatsby and his love for the beautiful Daisy Buchanan, of lavish parties on Long Island at a time when The New York Times noted “gin was the national dr THE GREAT GATSBY, F. Scott Fitzgerald’s third book, stands as the supreme achievement of his career. This exemplary novel of the Jazz Age has been acclaimed by generations of readers. The story of the fabulously wealthy Jay Gatsby and his love for the beautiful Daisy Buchanan, of lavish parties on Long Island at a time when The New York Times noted “gin was the national drink and sex the national obsession,” it is an exquisitely crafted tale of America in the 1920s.The Great Gatsby is one of the great classics of twentieth-century literature. ...more",
  "category": "Default",
  "price_excl_tax": 36.05,
  "price_incl_tax": 36.05,
  "availability": "In stock",
  "number_of_reviews": 0,
  "image_URL_of_the_book_cover": "http://books.toscrape.com/media/cache/21/69/21697f1564ae6776ca9280b17455c1b6.jpg",
  "rating": 4,
  "source_url": "http://books.toscrape.com/catalogue/the-great-gatsby_498/index.html",
  "crawl_timestamp": "2025-11-05T12:15:41.389184Z",
  "data_fingerprint": "0d0ddb89af557260d48ec559de0e33ef",
  "created_at": {
    "$date": "2025-11-05T12:06:56.891Z"
  },
  "updated_at": {
    "$date": "2025-11-05T12:15:41.412Z"
  }
}
```

### Sample Log Screenshot

Here is a log showing the scheduler starting and the test crawl completing successfully.

```bash
INFO:     Application startup complete.
--- STARTING FULL CRAWL ---
Fetching all category links...
Found 50 categories.
...
Crawling category page: ...
...
--- FULL CRAWL COMPLETE ---
```