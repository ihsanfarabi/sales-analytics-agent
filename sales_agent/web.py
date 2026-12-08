import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Self

import httpx
import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from sales_agent import telemetry
from sales_agent.ask import ask
from sales_agent.model import Model, OpenRouterModel
from sales_agent.tokens import verify

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
INDEX = Path(__file__).with_name("static") / "index.html"


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question
    clarification: Question | None = None
    original_question: Question | None = None

    @model_validator(mode="after")
    def validate_clarification(self) -> Self:
        if (self.clarification is None) != (self.original_question is None):
            raise ValueError("Kirim pertanyaan awal bersama klarifikasinya.")
        return self


def tenant_for_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
):
    slug = verify(credentials.credentials) if credentials else None
    if slug is None:
        raise HTTPException(401, "Masukkan token akses yang valid.", headers={"WWW-Authenticate": "Bearer"})
    return slug


def create_app(model: Model | None = None, today: Callable[[], date] = date.today) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        telemetry.setup()
        yield

    app = FastAPI(title="Analitik Penjualan", lifespan=lifespan)
    if model is None and (key := os.getenv("OPENROUTER_API_KEY")):
        model = OpenRouterModel(key)

    @app.exception_handler(psycopg.OperationalError)
    def database_unavailable(request, exc):
        return JSONResponse({"detail": "Basis data sedang tidak tersedia. Coba lagi."}, status_code=503)

    @app.get("/", response_class=FileResponse)
    def index():
        return FileResponse(INDEX, media_type="text/html")

    @app.post("/api/ask")
    def ask_question(body: AskRequest, slug: Annotated[str, Depends(tenant_for_token)]):
        if model is None:
            raise HTTPException(503, "Layanan model belum dikonfigurasi.")
        try:
            reply = ask(
                model,
                slug,
                body.original_question or body.question,
                mode="views",
                today=today(),
                clarification=body.clarification,
            )
        except httpx.HTTPError, ValueError:
            raise HTTPException(502, "Model gagal memberikan jawaban. Coba lagi.") from None
        result = reply.result
        return jsonable_encoder(
            {
                "action": reply.action,
                "sentences": reply.sentences,
                "sql": reply.sql,
                "columns": result.columns if result else [],
                "rows": result.rows if result else [],
                "truncated": result.truncated if result else False,
                "question_back": reply.question_back,
            },
            custom_encoder={Decimal: str},
        )

    return app
