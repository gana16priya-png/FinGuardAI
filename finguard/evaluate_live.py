"""Pilot benchmark of a real tool-capable OpenAI-compatible model.

Only synthetic evidence is sent. Results distinguish contract success from
fraud prediction accuracy; no generated summary is scored as fully factual.
"""
import argparse
import json
import os
import statistics
import time
from pathlib import Path
import httpx
import numpy as np
from .engine import Engine, Transaction
from .llm import run_llm, configured
from .model import ART

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--cases",type=int,default=8,choices=range(1,101))
    ap.add_argument("--local",action="store_true",help="Local model; zero external API fees, excludes compute/electricity.")
    ap.add_argument("--input-price",type=float,help="Provider USD per 1M input tokens")
    ap.add_argument("--output-price",type=float,help="Provider USD per 1M output tokens")
    ap.add_argument("--output",type=Path,default=ART/"live_llm_evaluation.json")
    ap.add_argument("--timeout",type=float,default=90)
    args=ap.parse_args()
    if not configured(): ap.error("Set FINGUARD_LLM_URL and FINGUARD_LLM_MODEL first")
    if args.local and not os.environ["FINGUARD_LLM_URL"].startswith(("http://127.0.0.1:","http://localhost:")):
        ap.error("--local requires loopback endpoint")
    if any(x is not None and x<0 for x in (args.input_price,args.output_price)):
        ap.error("Prices must be nonnegative")
    engine=Engine()
    rows=[]
    # Fixed most recent held-out records, selected independently of the responses or labels.
    for raw in engine.cases(args.cases):
        tx=Transaction(**raw)
        state={"tx":tx.model_dump()}
        state.update(engine.risk(state));state.update(engine.links(state));state.update(engine.retrieve(state))
        evidence={"risk_score":state["risk"],"entity_graph":state["graph"],"policy_search":state["policies"]}
        responses=[]
        def capture(response):
            response.read()
            try:
                obj=response.json()
                msg=obj.get("choices",[{}])[0].get("message",{})
                responses.append({"status":response.status_code,"usage":obj.get("usage",{}),
                    "tool_calls":[c.get("function",{}).get("name") for c in (msg.get("tool_calls") or [])],
                    "content":msg.get("content"),"finish_reason":obj.get("choices",[{}])[0].get("finish_reason")})
            except (ValueError,IndexError,TypeError,AttributeError):
                responses.append({"status":response.status_code,"usage":{},"tool_calls":[]})
        start=time.perf_counter()
        output=None;error=None
        try:
            with httpx.Client(timeout=args.timeout,trust_env=False if args.local else True,event_hooks={"response":[capture]}) as client:
                output=run_llm(evidence,client)
        except Exception as exc:
            # Do not log API headers or URLs, and avoid exposing provider error bodies.
            error=str(exc) if isinstance(exc,(ValueError,json.JSONDecodeError)) else type(exc).__name__
        elapsed=(time.perf_counter()-start)*1000
        usage={k:sum(int(r.get("usage",{}).get(k,0) or 0) for r in responses) for k in ("prompt_tokens","completion_tokens")}
        # Measure exact, machine-checkable evidence-copy accuracy if the response includes facts.
        # The LLM must reproduce the model's score, review flag and shared account count.
        parsed={}
        for response in reversed(responses):
            try:
                content=response.get("content")
                parsed=json.loads(content) if content else {}
                if isinstance(parsed,dict):break
            except (ValueError,TypeError):pass
        facts=parsed.get("facts",{}) if isinstance(parsed,dict) else {}
        expected={"risk_score":state["risk"]["score"],"review":state["risk"]["review"],"shared_accounts":state["graph"]["shared_accounts"]}
        correct={
            "risk_score":type(facts.get("risk_score")) in (int,float) and abs(facts["risk_score"]-expected["risk_score"])<=1e-6,
            "review":type(facts.get("review")) is bool and facts["review"]==expected["review"],
            "shared_accounts":type(facts.get("shared_accounts")) is int and facts["shared_accounts"]==expected["shared_accounts"]
        } if isinstance(facts,dict) else dict.fromkeys(expected,False)
        row={"tx_id":tx.tx_id,"valid_advisory":output is not None,"error":error,"latency_ms":round(elapsed,2),
             "usage":usage,"expected_facts":expected,"fact_checks":correct,"output":output,"responses":responses}
        rows.append(row)
        print(tx.tx_id,"PASS" if output else "FALLBACK",round(elapsed,1),"ms",error or "",flush=True)
    prompt=sum(r["usage"]["prompt_tokens"] for r in rows)
    completion=sum(r["usage"]["completion_tokens"] for r in rows)
    cost=0.0 if args.local else (prompt*args.input_price+completion*args.output_price)/1e6 if args.input_price is not None and args.output_price is not None else None
    valid=sum(r["valid_advisory"] for r in rows)
    checks=sum(sum(r["fact_checks"].values()) for r in rows)
    summary={
        "model":os.environ["FINGUARD_LLM_MODEL"],"cases":len(rows),"case_selection":"Most recent held-out records (fixed order)",
        "strict_advisory_success":valid,"fallback_cases":len(rows)-valid,
        "evidence_field_accuracy":checks/(len(rows)*3),"evidence_fields_correct":checks,"evidence_fields_total":len(rows)*3,
        "fact_metric_note":"Exact match of three structured returned fields to observed tool data, missing/invalid fields counted incorrect; not general factuality or fraud classification accuracy.",
        "p50_ms":float(np.percentile([r["latency_ms"] for r in rows],50)),
        "p95_ms":float(np.percentile([r["latency_ms"] for r in rows],95)),
        "prompt_tokens":prompt,"completion_tokens":completion,"external_api_cost_usd":cost,
        "cost_note":"Local inference: no paid API, excludes hardware/electricity." if args.local else "Provider token cost from supplied prices only; null if not supplied.",
        "rows":rows
    }
    args.output.write_text(json.dumps(summary,indent=2))
    print(json.dumps({k:v for k,v in summary.items() if k!="rows"},indent=2))
if __name__=="__main__":main()
