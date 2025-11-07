import os
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from dotenv import load_dotenv

# Load .env file to get the secret
load_dotenv()

# Define the name of the header we will look for
API_KEY_NAME = "x-api-key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=True)

# Get the API key from the environment
SECRET_API_KEY = os.getenv("API_KEY_SECRET")

if not SECRET_API_KEY:
    raise ValueError("API_KEY_SECRET is not set in the environment.")


async def get_api_key(key: str = Security(api_key_header)):
    """
    Dependency function to validate the API key.
    """
    if key == SECRET_API_KEY:
        return key  # Key is valid

    # If the key is invalid, raise an error
    raise HTTPException(
        status_code=401,
        detail="Invalid API Key",
    )
