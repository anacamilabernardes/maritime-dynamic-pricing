from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from decision import decide, DATA
from threading import Lock

app = FastAPI(title="Cabotage | D-20", version="1.0")
lock = Lock()


@app.get("/decision")
def run(
    price: float = Query(2650, gt=0, le=100000),
    size: int = Query(50, ge=1, le=95),
    demand: float = Query(1, ge=0.5, le=2),
    cost: float = Query(1, ge=0.5, le=2),
    cancel: float = Query(0.08, ge=0, lt=1),
):
    with lock:
        return decide(price, size, demand, cost, cancel)


@app.get("/", response_class=HTMLResponse)
def home():
    return (DATA.parent / "index.html").read_text()
