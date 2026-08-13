from fastapi import FastAPI

from app.api.analysis import router as analysis_router


def create_app() -> FastAPI:
    app = FastAPI(title="FrameLens AI", version="0.1.0")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(analysis_router)
    return app


app = create_app()
