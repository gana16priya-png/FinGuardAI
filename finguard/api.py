from contextlib import asynccontextmanager
from pathlib import Path
import json
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from .engine import Engine, Transaction
from .model import ART

@asynccontextmanager
async def lifespan(app):
    app.state.engine=Engine()
    yield

app=FastAPI(title="FinGuard AI",version="1.0.0",lifespan=lifespan)
@app.get("/api/health")
def health():
    return {"status":"ready","data":"synthetic"}
@app.get("/api/cases")
def cases(request:Request):
    return request.app.state.engine.cases()
@app.post("/api/analyze")
def analyze(tx:Transaction,request:Request):
    return request.app.state.engine.analyze(tx)
@app.get("/api/metrics")
def metrics():
    model=json.loads((ART/"model_metrics.json").read_text())
    path=ART/"evaluation.json"
    live=ART/"live_llm_evaluation.json"
    record=json.loads(live.read_text()) if live.exists() else None
    if record: record={k:v for k,v in record.items() if k!="rows"}
    capacity=ART/"review_capacity.json"
    return {"model":model,"workflow":json.loads(path.read_text()) if path.exists() else None,"live_llm":record,
            "review_capacity":json.loads(capacity.read_text()) if capacity.exists() else None}
app.mount("/",StaticFiles(directory=Path(__file__).resolve().parents[1]/"web",html=True),name="frontend")
