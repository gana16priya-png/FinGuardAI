"""Fixed alert-budget evaluation of the previously selected held-out model."""
import json
import joblib
import numpy as np
from .model import ART, generate, train

def evaluate():
    if not (ART/"model.joblib").exists():
        train()
    bundle=joblib.load(ART/"model.joblib")
    test=generate().iloc[6400:]
    y=test.fraud.to_numpy()
    scores=bundle["model"].predict_proba(test[bundle["features"]])[:,1]
    # Exact top 5% by predicted score; ties resolved by original chronological row order.
    budget=int(len(test)*.05)
    indices=np.argsort(-scores,kind="stable")[:budget]
    def report(mask):
        alerts=int(mask.sum()); tp=int(y[mask].sum())
        return {"alerts":alerts,"alert_rate":alerts/len(y),"tp":tp,"fp":alerts-tp,
                "fn":int(y.sum())-tp,"precision":tp/alerts,"recall":tp/int(y.sum())}
    rank_mask=np.zeros(len(y),dtype=bool);rank_mask[indices]=True
    result={"model":bundle["name"],"test_size":len(y),"fraud_count":int(y.sum()),
            "fraud_prevalence":float(y.mean()),"selection":"Test top 5% ranked by predicted risk, no label-based tuning; a batch review budget, not a deployment threshold.",
            "validation_f2":report(scores>=bundle["threshold"]),"top_5_percent":report(rank_mask)}
    (ART/"review_capacity.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

if __name__=="__main__":evaluate()
