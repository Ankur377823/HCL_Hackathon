from fastapi import FastAPI

app = FastAPI(title="HCL HACKATHON")


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Return the service health status."""
    return {"status": "ok", "service": app.title}

