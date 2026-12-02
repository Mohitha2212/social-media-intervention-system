"""
MindfulScroll FastAPI backend.
Run from the project root:  uvicorn backend.main:app --reload
"""
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # lets "from ml.predict import ..." work from anywhere
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import service
from backend.limits import cross_field_errors
from backend.schemas import UsageInput
from backend.storage import StorageError
from ml.predict import ModelNotAvailableError, model_is_available

log = logging.getLogger("mindfulscroll")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="MindfulScroll API", version="1.0.0",
              description="Experimental social media usage-pattern estimates (not a diagnosis).")

# Allow the frontend (VS Code Live Server, or any localhost port) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def ok(data, message="OK", status=200):
    return JSONResponse({"success": True, "message": message, "data": data}, status_code=status)


def fail(status, code, message, details=None):
    return JSONResponse({"success": False, "error": {"code": code, "message": message, "details": details or []}},
                        status_code=status)


FRIENDLY = {
    "missing": "This field is required.",
    "int_parsing": "Please enter a whole number.",
    "int_from_float": "Please enter a whole number.",
    "float_parsing": "Please enter a number.",
    "finite_number": "Please enter a valid number.",
    "extra_forbidden": "Unexpected field.",
}


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    details = []
    for err in exc.errors():
        field = str(err["loc"][-1]) if err["loc"] else "body"
        if err["type"] in FRIENDLY:
            msg = FRIENDLY[err["type"]]
        elif err["type"] == "greater_than_equal":
            msg = f"Must be {err['ctx']['ge']} or more."
        elif err["type"] == "less_than_equal":
            msg = f"Must be {err['ctx']['le']} or less."
        else:
            msg = "Invalid value."
        details.append({"field": field, "message": msg})
    return fail(422, "VALIDATION_ERROR", "Some inputs need fixing.", details)


@app.exception_handler(Exception)
async def unexpected_handler(request: Request, exc: Exception):
    log.exception("Unexpected error")  # full details go to the server log only
    return fail(500, "INTERNAL_ERROR", "Something went wrong on the server. Please try again.")


@app.get("/")
def root():
    return ok({"name": "MindfulScroll API", "status": "running", "docs": "/docs"}, "MindfulScroll API is running.")


@app.get("/health")
def health():
    model_ok = model_is_available()
    storage_ok = service.store.is_writable()
    data = {"api": "ok", "model_loaded": model_ok, "storage_writable": storage_ok}
    return ok(data, "Healthy." if model_ok and storage_ok else "Running with problems.")


@app.post("/predict")
def predict(payload: UsageInput):
    values = payload.model_dump()
    problems = cross_field_errors(values)
    if problems:
        return fail(422, "VALIDATION_ERROR", "Some inputs need fixing.", problems)
    try:
        return ok(service.analyze(values), "Analysis complete.")
    except ModelNotAvailableError:
        return fail(503, "MODEL_UNAVAILABLE",
                    "The prediction model isn't ready. Ask the project owner to run: python ml/train_model.py")
    except StorageError:
        return fail(500, "STORAGE_ERROR", "Your result couldn't be saved, so it wasn't recorded. Please try again.")


@app.get("/history")
def get_history(limit: int = Query(200, ge=1, le=1000)):
    return ok(service.history(limit), "History loaded.")


@app.get("/history/weekly")
def get_weekly():
    return ok(service.weekly_stats(), "Weekly statistics loaded.")


# Optional: also serve the website at http://127.0.0.1:8000/app/ (no Live Server needed)
if (ROOT / "frontend").exists():
    app.mount("/app", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")
