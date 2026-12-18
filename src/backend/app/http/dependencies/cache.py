from fastapi import Response


async def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


async def private_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"
