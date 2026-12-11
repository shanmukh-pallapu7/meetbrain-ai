from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api import router


app = FastAPI(
    title="MeetBrain AI",
    version="2.0.0",
    description="Meeting intelligence and organizational knowledge API",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # The default response includes rejected input, which can contain credentials.
    details = [
        {"loc": issue["loc"], "msg": issue["msg"], "type": issue["type"]}
        for issue in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


app.include_router(router)
