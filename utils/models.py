from pydantic import BaseModel, HttpUrl, Field, ConfigDict
from pydantic_core import core_schema
from datetime import datetime, timezone
from typing import Optional, Any
from bson.objectid import ObjectId


class PyObjectId(str):
    """
    A custom Pydantic type for MongoDB's ObjectId.
    It serializes to a string and validates from a string.
    """

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: Any
    ) -> core_schema.CoreSchema:
        """
        Return a CoreSchema that validates a string as an ObjectId.
        """
        return core_schema.json_or_python_schema(
            json_schema=core_schema.str_schema(),
            python_schema=core_schema.union_schema(
                [
                    # Allow validation from an existing ObjectId
                    core_schema.is_instance_schema(ObjectId),
                    # Allow validation from a string
                    core_schema.chain_schema(
                        [
                            core_schema.str_schema(),
                            core_schema.no_info_plain_validator_function(cls.validate),
                        ]
                    ),
                ]
            ),
            serialization=core_schema.plain_serializer_function_ser_schema(
                lambda x: str(x)
            ),
        )

    @classmethod
    def validate(cls, v: str) -> ObjectId:
        """Validate that the given string is a valid ObjectId."""
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)


class Book(BaseModel):
    """
    Pydantic Schema for a Book.
    """

    name: str
    description: Optional[str] = None
    category: str
    price_excl_tax: float
    price_incl_tax: float
    availability: str
    num_reviews: int = Field(alias="number_of_reviews")
    image_url: HttpUrl = Field(alias="image_URL_of_the_book_cover")
    rating: int
    source_url: HttpUrl
    crawl_timestamp: datetime
    data_fingerprint: Optional[str] = None

    model_config = ConfigDict(
        validate_by_name=True,
        from_attributes=True,
    )


class BookInDB(Book):
    """
    A model that includes the MongoDB '_id' field.
    """

    id: PyObjectId = Field(alias="_id")

    model_config = ConfigDict(
        validate_by_name=True,
        from_attributes=True,
        populate_by_name=True,
    )


class BookChangeLog(BaseModel):
    """
    Pydantic Schema for a single entry in the change_log collection.
    """

    id: PyObjectId = Field(default_factory=ObjectId, alias="_id")
    type: str  # e.g., "new", "update"
    book_source_url: HttpUrl
    book_name: str
    timestamp: datetime = Field(default_factory=datetime.now(timezone.utc))
    details: dict  # e.g., {"field": "price", "old": 19.99, "new": 18.99}

    model_config = ConfigDict(
        validate_by_name=True, from_attributes=True, populate_by_name=True
    )
