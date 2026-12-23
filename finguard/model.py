"""Synthetic data and leakage-aware, chronological fraud model experiment."""
from pathlib import Path
import json
import sqlite3
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (average_precision_score, roc_auc_score, precision_score,
                             recall_score, f1_score, fbeta_score, confusion_matrix, brier_score_loss)

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
FEATURES = ["amount", "account_age_days", "attempts_1h", "new_device", "cross_border",
            "merchant_dispute_rate", "hour"]
SEED = 42

def generate(n=8000, seed=SEED):
    rng = np.random.default_rng(seed)
    user = rng.integers(0, 700, n)
    merchant = rng.integers(0, 60, n)
    # A few intentionally shared devices; device-sharing is evidence, not a fraud label.
    shared = rng.random(n) < .12
    dev = np.where(shared, rng.integers(700, 720, n), user)
    age = rng.integers(1, 1500, n)
    amount = np.round(np.clip(rng.lognormal(4.5, 1.25, n), 1, 10000), 2)
    attempts = rng.poisson(2.1, n)
    new = rng.binomial(1, .18, n)
    cross = rng.binomial(1, .15, n)
    dispute = np.round(rng.beta(1.3, 24, 60)[merchant], 4)
    hour = rng.integers(0, 24, n)
    # A stochastic, nonlinear toy ground truth, no downstream/label-derived inputs.
    logit = (-4.7 + .65*np.log1p(amount/100) + .9*(age < 30) +
             .27*attempts + .85*new + .6*cross + 7*dispute +
             1.1*((attempts >= 5) & (new == 1)) + .5*(hour < 5) +
             .55*shared + rng.normal(0,.4,n))
    p = 1/(1+np.exp(-logit))
    y = rng.binomial(1,p)
    return pd.DataFrame(dict(tx_id=[f"TX-{i+1:05d}" for i in range(n)],
        timestamp=pd.date_range("2026-01-01", periods=n, freq="5min").astype(str),
        customer_id=[f"C-{i:03d}" for i in user], merchant_id=[f"M-{i:02d}" for i in merchant],
        device_id=[f"D-{i:03d}" for i in dev], amount=amount, account_age_days=age,
        attempts_1h=attempts, new_device=new, cross_border=cross,
        merchant_dispute_rate=dispute, hour=hour, fraud=y))

def choose_threshold(y, p):
    candidates=np.linspace(.05,.95,91)
    return float(max(candidates,key=lambda t: fbeta_score(y,p>=t,beta=2,zero_division=0)))

def metrics(y,p,t):
    pred=p>=t
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return dict(pr_auc=float(average_precision_score(y,p)),roc_auc=float(roc_auc_score(y,p)),
      precision=float(precision_score(y,pred,zero_division=0)),recall=float(recall_score(y,pred,zero_division=0)),
      f1=float(f1_score(y,pred,zero_division=0)),brier=float(brier_score_loss(y,p)),
      threshold=float(t),confusion=dict(tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp)))

def train():
    ART.mkdir(exist_ok=True)
    df=generate()
    train_df,val_df,test_df=df.iloc[:4800],df.iloc[4800:6400],df.iloc[6400:]
    models={
      "Logistic regression":(make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000,random_state=SEED)), FEATURES),
      "Gradient boosting":(HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=12,l2_regularization=3,random_state=SEED), FEATURES),
      "Ablation: no behavioral signals":(HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=12,l2_regularization=3,random_state=SEED),["amount","account_age_days","merchant_dispute_rate","hour"])
    }
    results={}; fitted={}
    for name,(model,cols) in models.items():
        model.fit(train_df[cols],train_df.fraud)
        vp=model.predict_proba(val_df[cols])[:,1]
        threshold=choose_threshold(val_df.fraud,vp)
        p=model.predict_proba(test_df[cols])[:,1]
        results[name]={"validation_pr_auc":float(average_precision_score(val_df.fraud,vp)),**metrics(test_df.fraud,p,threshold)}
        fitted[name]=(model,cols,threshold)
    selected=max(list(models)[:2], key=lambda k:results[k]["validation_pr_auc"])
    model,cols,threshold=fitted[selected]
    # Write atomically enough for a single-user offline demo; no untrusted pickle loading.
    joblib.dump(dict(model=model,features=cols,threshold=threshold,name=selected),ART/"model.joblib")
    with sqlite3.connect(ART/"transactions.sqlite") as con:
        df.to_sql("transactions",con,if_exists="replace",index=False)
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS tx_idx ON transactions(tx_id)")
    summary=dict(seed=SEED, dataset={"total":len(df),"train":len(train_df),"validation":len(val_df),"test":len(test_df),
                    "test_fraud_count":int(test_df.fraud.sum()),"test_prevalence":float(test_df.fraud.mean())},
                 selected_model=selected,selection="Highest validation PR-AUC (average precision); F2 threshold chosen on validation only.",
                 models=results)
    (ART/"model_metrics.json").write_text(json.dumps(summary,indent=2))
    return summary

if __name__=="__main__":
    print(json.dumps(train(),indent=2))
