"""Offline benchmark: generated holdout retrieval prompts, stage completion and latency."""
import json
from time import perf_counter
import numpy as np
from .engine import Engine, Transaction
from .model import ART
from .llm import configured

QUERIES=[
 ("large purchase unusual spending value","P01"),("high transaction amount comparison","P01"),
 ("new device repeated payment attempts","P02"),("velocity account takeover authentication","P02"),
 ("linked customer accounts same shared device","P03"),("shared device connected accounts graph","P03"),
 ("international cross border shopping travel","P04"),("cross border payment geography","P04"),
 ("merchant chargebacks dispute rate","P05"),("merchant dispute review history","P05"),
 ("human review private personal information","P06"),("uncertain high risk escalate human","P06"),
 ("recently opened account age","P07"),("young account authentication behavior","P07"),
 ("model scores uncertain cite evidence","P08"),("fabricate investigation result model","P08"),
 ("overnight unusual transaction hour","P09"),("payment time overnight contextual indicators","P09")
]
def evaluate():
    if configured(): raise RuntimeError("Offline evaluation only: unset FINGUARD_LLM_URL/MODEL.")
    e=Engine()
    hits=[]; rr=[]; query_rows=[]
    for q,expected in QUERIES:
        found=[x["id"] for x in e.index.search(q,3)]
        hit=expected in found; rank=found.index(expected)+1 if hit else None
        hits.append(int(hit));rr.append(1/rank if hit else 0)
        query_rows.append({"query":q,"expected":expected,"retrieved":found,"rank":rank})
    times=[]; complete=0; valid_citations=0; graph_cases=0
    for raw in e.cases(100):
        tx=Transaction(**raw)
        start=perf_counter();r=e.analyze(tx);times.append((perf_counter()-start)*1000)
        complete+=len(r["trace"])==4 and all(x["status"]=="ok" for x in r["trace"])
        valid_citations+=bool(r["report"]["citations"]) and set(r["report"]["citations"])<=set(x["id"] for x in r["policies"])
        graph_cases+=r["graph"]["shared_accounts"]>=2
    result={"retrieval":{"queries":len(hits),"hit_at_3":float(np.mean(hits)),"mrr_at_3":float(np.mean(rr)),"rows":query_rows},
      "workflow":{"cases":len(times),"completed":complete,"valid_citations":valid_citations,
                  "shared_device_cases":graph_cases,"p50_ms":float(np.percentile(times,50)),
                  "p95_ms":float(np.percentile(times,95)),"external_llm_cost_usd":0,
                  "mode":"offline deterministic synthesis; no LLM quality/cost benchmark"}}
    (ART/"evaluation.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({**result,"retrieval":{k:v for k,v in result["retrieval"].items() if k!="rows"}},indent=2))
if __name__=="__main__":evaluate()
