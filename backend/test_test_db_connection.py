
import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings


async def test_connection():
    engine = create_async_engine(
        settings.TEST_DATABASE_URL,
        echo=False
    )

    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT current_database()")
            )

            database_name = result.scalar_one()

            print("Test database connected successfully!")
            print("Database:", database_name)

            assert database_name == "smartserve_test_db"

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(test_connection())
