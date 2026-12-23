"""LangGraph workflow of bounded, read-only specialist stages."""
from typing import TypedDict
from time import perf_counter
import json
import sqlite3
import threading
import joblib
import networkx as nx
import pandas as pd
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel, ConfigDict, Field
from .model import ART, FEATURES, train
from .policies import PolicyIndex
from .llm import configured, run_llm

class Transaction(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    tx_id:str=Field(default="SIM-CUSTOM",pattern=r"^[A-Za-z0-9-]{1,30}$")
    customer_id:str=Field(pattern=r"^C-[0-9]{3}$")
    merchant_id:str=Field(pattern=r"^M-[0-9]{2}$")
    device_id:str=Field(pattern=r"^D-[0-9]{3}$")
    amount:float=Field(gt=0,le=10000)
    account_age_days:int=Field(ge=1,le=10000)
    attempts_1h:int=Field(ge=0,le=100)
    new_device:int=Field(ge=0,le=1)
    cross_border:int=Field(ge=0,le=1)
    merchant_dispute_rate:float=Field(ge=0,le=1)
    hour:int=Field(ge=0,le=23)
class State(TypedDict,total=False):
    tx:dict
    risk:dict
    graph:dict
    policies:list
    query:str
    report:dict
    trace:list

class Engine:
    def __init__(self):
        if not all((ART/f).exists() for f in ("model.joblib","transactions.sqlite","model_metrics.json")):
            train()
        self.bundle=joblib.load(ART/"model.joblib")
        self.index=PolicyIndex()
        self.graph=nx.Graph()
        # Only training-window transactions; no test labels/current or future transactions.
        with sqlite3.connect(ART/"transactions.sqlite") as db:
            hist=pd.read_sql_query("SELECT customer_id,merchant_id,device_id FROM transactions ORDER BY timestamp LIMIT 4800",db)
        for r in hist.itertuples(index=False):
            for a,b in [(r.customer_id,r.device_id),(r.customer_id,r.merchant_id)]:
                self.graph.add_edge(a,b,count=self.graph.get_edge_data(a,b,{}).get("count",0)+1)
        workflow=StateGraph(State)
        for name,func in [("risk",self.risk),("graph",self.links),("retrieval",self.retrieve),("review",self.review)]:
            workflow.add_node(name,func)
        workflow.add_edge(START,"risk"); workflow.add_edge("risk","graph")
        workflow.add_edge("graph","retrieval"); workflow.add_edge("retrieval","review"); workflow.add_edge("review",END)
        self.workflow=workflow.compile()
        self.lock=threading.Lock()

    def risk(self,s):
        start=perf_counter(); tx=s["tx"]; model=self.bundle["model"]; cols=self.bundle["features"]
        p=float(model.predict_proba(pd.DataFrame([{k:tx[k] for k in cols}]))[0,1])
        signals=[]
        for flag, msg, key in [(tx["amount"]>=500,"High transaction value","unusual transaction amount spending"),
          (tx["attempts_1h"]>=5,"Repeated attempts","velocity repeated payment attempts"),
          (tx["new_device"],"New device","new device authentication"),
          (tx["cross_border"],"Cross-border payment","cross border international"),
          (tx["merchant_dispute_rate"]>=.08,"Elevated merchant disputes","merchant dispute rate chargebacks"),
          (tx["account_age_days"]<30,"Recently opened account","young account age authentication"),
          (tx["hour"]<5,"Overnight transaction","overnight unusual transaction hour")]:
            if flag: signals.append({"label":msg,"query":key})
        result={"score":round(p,6),"threshold":self.bundle["threshold"],
                "review":p>=self.bundle["threshold"],"model":self.bundle["name"],"signals":signals}
        return {"risk":result,"trace":[{"stage":"Risk model","ms":round((perf_counter()-start)*1000,2),"status":"ok"}]}
    def links(self,s):
        start=perf_counter(); tx=s["tx"]; device=tx["device_id"]; g=self.graph
        customers=sorted(n for n in g.neighbors(device) if n.startswith("C-")) if device in g else []
        neighbors=[n for n in customers if n!=tx["customer_id"]]
        # Return a bounded neighborhood, with actual historical edges only plus marked current edges.
        nodes={tx["customer_id"],tx["merchant_id"],device,*neighbors[:8]}
        edges=[{"source":a,"target":b,"count":int(d["count"]),"current":False} for a,b,d in g.subgraph(nodes).edges(data=True)]
        for b in (device,tx["merchant_id"]):
            if not any({e["source"],e["target"]}=={tx["customer_id"],b} for e in edges):
                edges.append({"source":tx["customer_id"],"target":b,"count":0,"current":True})
        out={"shared_accounts":len(neighbors),"historical_accounts":customers,"nodes":[{"id":n,"kind":{"C":"customer","M":"merchant","D":"device"}[n[0]]} for n in sorted(nodes)],
             "edges":edges,"history_window":"First 4,800 synthetic transactions"}
        return {"graph":out,"trace":s["trace"]+[{"stage":"Entity graph","ms":round((perf_counter()-start)*1000,2),"status":"ok"}]}
    def retrieve(self,s):
        start=perf_counter()
        q=" ".join(x["query"] for x in s["risk"]["signals"]) or "human review model limitations evidence"
        if s["graph"]["shared_accounts"]>=2:q+=" shared device connected customer accounts graph"
        docs=self.index.search(q,3)
        return {"query":q,"policies":docs,"trace":s["trace"]+[{"stage":"Policy retrieval","ms":round((perf_counter()-start)*1000,2),"status":"ok"}]}
    def review(self,s):
        start=perf_counter(); r=s["risk"]; g=s["graph"]
        signals=", ".join(x["label"].lower() for x in r["signals"]) or "no configured contextual flags"
        note=(f"Model score {r['score']:.1%} is {'above' if r['review'] else 'below'} the validation-selected review threshold. "
              f"Observed context: {signals}. The device has {g['shared_accounts']} other historical linked accounts. "
              "These are risk indicators, not proof of fraud. A human should verify the evidence.")
        out={"mode":"offline-evidence","summary":note,"citations":[d["id"] for d in s["policies"]],
             "calls":[],"usage":{"prompt_tokens":0,"completion_tokens":0},"fallback":False}
        status="ok"
        if configured():
            try:
                generated=run_llm({"risk_score":r,"entity_graph":g,"policy_search":s["policies"]})
                # Structured validation is not factuality grading. The pilot found incorrect free text
                # even when every exact fact and citation passed the contract. Never show it as advice.
                generated.pop("summary",None)
                out.update(generated)
                out["mode"]="llm-verified-evidence"
                out["generated_prose_displayed"]=False
            except Exception: out["fallback"]=True; status="offline fallback"
        return {"report":out,"trace":s["trace"]+[{"stage":"Evidence synthesis","ms":round((perf_counter()-start)*1000,2),"status":status}]}
    def analyze(self,tx):
        start=perf_counter()
        with self.lock: result=self.workflow.invoke({"tx":tx.model_dump()})
        result["latency_ms"]=round((perf_counter()-start)*1000,2)
        result["notice"]="Synthetic research demo. No automatic financial decisions. Scores are not calibrated for real transactions."
        return result
    def cases(self,limit=15):
        with sqlite3.connect(ART/"transactions.sqlite") as db:
            ds=pd.read_sql_query("SELECT * FROM transactions ORDER BY timestamp DESC LIMIT ?",db,params=(limit,))
        return ds.drop(columns=["fraud","timestamp"]).to_dict(orient="records")
