# In crawler/scraper.py
import httpx
import asyncio
import re
import hashlib
import traceback
from bs4 import BeautifulSoup
from typing import Optional
from urllib.parse import urljoin
from datetime import datetime, timezone
from tenacity import (
    retry,
    wait_exponential,
    stop_after_attempt,
    retry_if_exception_type,
)

from utils.models import Book
from utils.db import db

# This will retry 3 times on specific errors,
# waiting 2s, then 4s.
retry_async = retry(
    wait=wait_exponential(multiplier=2, min=2, max=10),
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type(
        (httpx.TimeoutException, httpx.ReadTimeout, httpx.ReadError, httpx.NetworkError)
    ),
)


def clean_price(price_str: str) -> float:
    return float(re.sub(r"[^0-9.]", "", price_str))


def clean_rating(rating_class: list) -> int:
    rating_map = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
    for r_class in rating_class:
        if r_class in rating_map:
            return rating_map[r_class]
    return 0


@retry_async
async def fetch_and_parse_book(
    client: httpx.AsyncClient,
    book_page_url: str,
    semaphore: asyncio.Semaphore,
) -> Optional[Book]:
    try:
        async with semaphore:
            # print(f"  Fetching book: {book_page_url}")
            response = await client.get(book_page_url)

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        article = soup.find("article", class_="product_page")
        if not article:
            return None

        product_table = {
            row.th.text: row.td.text
            for row in article.find("table", class_="table").find_all("tr")
        }
        name = article.find("div", class_="product_main").h1.text
        desc_tag = soup.find("div", id="product_description")
        description = desc_tag.find_next_sibling("p").text if desc_tag else None
        category = soup.find("ul", class_="breadcrumb").find_all("a")[2].text
        price_excl_tax = clean_price(product_table.get("Price (excl. tax)"))
        price_incl_tax = clean_price(product_table.get("Price (incl. tax)"))
        availability_raw = product_table.get("Availability")
        availability = availability_raw.split(" (")[0]
        num_reviews = int(product_table.get("Number of reviews", 0))
        relative_img_url = article.find("div", class_="item").img["src"]
        image_url = urljoin(book_page_url, relative_img_url)
        rating_classes = article.find("p", class_="star-rating")["class"]
        rating = clean_rating(rating_classes)

        book_data = {
            "name": name,
            "description": description,
            "category": category,
            "price_excl_tax": price_excl_tax,
            "price_incl_tax": price_incl_tax,
            "availability": availability,
            "number_of_reviews": num_reviews,
            "image_URL_of_the_book_cover": image_url,
            "rating": rating,
            "source_url": book_page_url,
            "crawl_timestamp": datetime.now(timezone.utc),
        }

        fingerprint_str = f"{price_excl_tax}{availability}{num_reviews}"
        book_data["data_fingerprint"] = hashlib.md5(
            fingerprint_str.encode()
        ).hexdigest()

        return Book(**book_data)

    except httpx.HTTPStatusError as e:
        print(f"HTTP error for {book_page_url}: {e}")
        return None
    except Exception as e:
        print(f"An error occurred while parsing {book_page_url}: {e}")
        return None


@retry_async
async def crawl_category(
    client: httpx.AsyncClient,
    category_url: str,
    semaphore: asyncio.Semaphore,
):
    print(f"Crawling category page: {category_url}")

    try:
        async with semaphore:
            response = await client.get(category_url)

        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        book_links = []
        for article in soup.find_all("article", class_="product_pod"):
            book_relative_url = article.h3.a["href"]
            book_absolute_url = urljoin(category_url, book_relative_url)
            book_links.append(book_absolute_url)

        print(f"  Found {len(book_links)} books on this page.")

        if book_links:
            tasks = [fetch_and_parse_book(client, url, semaphore) for url in book_links]
            parsed_books = await asyncio.gather(*tasks)

            for book in parsed_books:
                if book is not None:
                    await db.process_crawled_book(book)

        next_page_tag = soup.find("li", class_="next")
        if next_page_tag and next_page_tag.a:
            next_page_relative_url = next_page_tag.a["href"]
            next_page_absolute_url = urljoin(category_url, next_page_relative_url)
            await crawl_category(client, next_page_absolute_url, semaphore)

    except httpx.HTTPStatusError as e:
        print(f"HTTP error for category {category_url}: {e}")
    except Exception as e:
        print(f"An error occurred for category {category_url}:")
        print(traceback.format_exc())


async def run_full_crawl():
    print("--- STARTING FULL CRAWL ---")
    base_url = "http://books.toscrape.com/"

    semaphore = asyncio.Semaphore(5)

    async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
        try:
            print("Fetching all category links...")

            async with semaphore:
                response = await client.get(base_url)

            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            category_tags = soup.find("ul", class_="nav-list").find("ul").find_all("a")
            category_urls = [urljoin(base_url, tag["href"]) for tag in category_tags]
            print(f"Found {len(category_urls)} categories.")

            crawl_tasks = [
                crawl_category(client, url, semaphore) for url in category_urls
            ]
            await asyncio.gather(*crawl_tasks)

        except Exception as e:
            print(f"--- FATAL CRAWL ERROR ---")
            print(traceback.format_exc())

    print("--- FULL CRAWL COMPLETE ---")


if __name__ == "__main__":

    async def main_manual_run():
        await db.create_indexes()
        await run_full_crawl()

    asyncio.run(main_manual_run())
