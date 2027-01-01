"""The page and its API, for one person on this computer. Start: python -m app.main"""
import re
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import unquote
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from .book import Book, Stop
from .find import CATEGORIES, FIELDS, PAID
from .read import MOST, NotRead, Reader, tidy

WEB = Path(__file__).parent / "web"; Day = Annotated[str, Field(pattern=r"^20\d\d-\d\d-\d\d$")]; TEXT = r"^[^\x00-\x1f\x7f]*$"


class Values(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    shop: str | None = Field(None, max_length=80, pattern=TEXT); tpin: str | None = Field(None, pattern=r"^\d{10}$"); day: date | None = None; number: str | None = Field(None, max_length=40, pattern=TEXT); total: int | None = Field(None, gt=0, lt=10**11); vat: int | None = Field(None, ge=0, lt=10**11); paid: Literal[PAID] | None = None; category: Literal[CATEGORIES] | None = None; note: str = Field("", max_length=300, pattern=TEXT); confirmed: list[str] = Field([], max_length=20)


SAY = {"tpin": "A TPIN has 10 digits", "total": "Please check the total", "vat": "Please check the VAT", "day": "Please check the day"}


def create(folder: Path, reader=None) -> FastAPI:
    book, reader = Book(folder), reader or Reader()
    @asynccontextmanager
    async def life(_): yield; book.close()
    app = FastAPI(title="Isla Receipts", docs_url=None, redoc_url=None, openapi_url=None, lifespan=life); app.state.book = book
    @app.middleware("http")
    async def guard(q: Request, go):
        host = q.headers.get("host", "").split(":")[0]; origin = q.headers.get("origin")
        if host not in ("127.0.0.1", "localhost", "testserver") or (q.method != "GET" and (origin and origin.split("//")[-1] != q.headers.get("host") or q.headers.get("x-isla") != "1")): return JSONResponse({"detail": "Only for the page on this computer"}, 403)
        r = await go(q); r.headers.update({"Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store" if q.url.path.startswith("/api") else "no-cache"}); return r
    @app.exception_handler(Stop)
    async def stop(_, e: Stop): return JSONResponse({"detail": str(e)}, e.status)
    @app.exception_handler(RequestValidationError)
    async def wrong(_, e): f = next((x for x in e.errors()[0]["loc"] if x in SAY), None); return JSONResponse({"detail": SAY.get(f, "Please check what you wrote")}, 422)
    @app.post("/api/receipts", status_code=201)
    async def add(q: Request):
        from starlette.concurrency import run_in_threadpool
        data = bytearray()
        async for part in q.stream():
            data += part
            if len(data) > MOST: raise Stop(413, "This photo is too large. Up to 12 MB is fine")
        def work(): photo, size = tidy(bytes(data)); return book.add(re.sub(r"[\x00-\x1f]", "", unquote(q.headers.get("x-name", "photo"))), photo, size, reader(photo))
        try: return await run_in_threadpool(work)
        except NotRead as e: raise Stop(422, str(e))
    @app.get("/api/receipts")
    def all_(): return {"rows": book.all(), "categories": CATEGORIES, "paid": PAID}
    @app.get("/api/receipts/{i}")
    def one(i: int): return book.one(i)
    @app.get("/api/receipts/{i}/photo")
    def photo(i: int): return FileResponse(book.photo(i), media_type="image/jpeg")
    @app.put("/api/receipts/{i}")
    def edit(i: int, v: Values): d = v.model_dump(mode="json"); ok = d.pop("confirmed"); return book.edit(i, {k: x if x != "" or k == "note" else None for k, x in d.items()}, ok)
    @app.post("/api/receipts/{i}/{what}")
    def act(i: int, what: Literal["finish", "reopen", "remove"]): return getattr(book, what)(i) or {}
    @app.get("/api/sums")
    def sums(a: Annotated[Day, Query(alias="from")], b: Annotated[Day, Query(alias="to")]): s = book.sums(a, b); s.pop("rows"); return s
    @app.get("/api/receipts.xlsx/{a}/{b}")
    def excel(a: Day, b: Day): return Response(book.excel(a, b), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="receipts-{a}-{b}.xlsx"'})
    app.mount("/", StaticFiles(directory=WEB, html=True)); return app


if __name__ == "__main__":
    import os, uvicorn
    port = int(os.environ.get("PORT", 8270)); folder = Path(os.environ.get("RECEIPTS_FOLDER", "receipts")); print(f"Open http://127.0.0.1:{port}"); uvicorn.run(create(folder), host="127.0.0.1", port=port, log_level="warning")
