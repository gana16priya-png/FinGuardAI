"""Fictional policy corpus and lexical vector retrieval; not PayPal policy."""
import faiss
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

POLICIES = [
 {"id":"P01","title":"Unusual transaction value","text":"High transaction amount or unusual spending value should trigger contextual review. Compare against customer history; amount alone never proves fraud."},
 {"id":"P02","title":"Velocity and new device","text":"Repeated payment attempts within an hour and new device access may indicate account takeover or automated abuse. Review device and authentication events before escalation."},
 {"id":"P03","title":"Shared devices and entity graph","text":"Shared device links across multiple customer accounts can suggest coordinated activity. Inspect connected accounts and shared device history; shared household or public devices may be legitimate."},
 {"id":"P04","title":"Cross-border transactions","text":"Cross border or international payment activity warrants context, such as travel or business activity. Geography alone must not justify adverse action."},
 {"id":"P05","title":"Merchant dispute history","text":"Elevated merchant dispute rate or chargebacks can warrant merchant risk review. Verify the time window and investigate merchant history rather than assuming customer fraud."},
 {"id":"P06","title":"Human review and privacy","text":"All risk assessments are decision support only. Escalate uncertain or high-risk cases for human review. Do not block payments automatically or reveal private personal information."},
 {"id":"P07","title":"Young account and authentication","text":"New or recently opened accounts and unfamiliar authentication behavior may need additional review; account age alone is not evidence of wrongdoing."},
 {"id":"P08","title":"Evidence and model limitations","text":"Treat AI model scores as uncertain estimates. Cite supporting evidence, distinguish observed signals from conclusions, and never fabricate an investigation result."},
 {"id":"P09","title":"Unusual transaction hour","text":"Transactions at overnight or unusual hours can be normal. Look at context and corroborating risk indicators rather than time alone."}
]
class PolicyIndex:
    def __init__(self):
        self.vectorizer=TfidfVectorizer(ngram_range=(1,2),stop_words="english")
        vectors=self.vectorizer.fit_transform([p["title"]+" "+p["text"] for p in POLICIES]).toarray().astype("float32")
        faiss.normalize_L2(vectors)
        self.index=faiss.IndexFlatIP(vectors.shape[1]); self.index.add(vectors)
    def search(self,query,k=3):
        v=self.vectorizer.transform([query]).toarray().astype("float32")
        if not np.any(v): return []
        faiss.normalize_L2(v)
        scores,ids=self.index.search(v,min(k,len(POLICIES)))
        return [{**POLICIES[i],"similarity":round(float(s),4)} for s,i in zip(scores[0],ids[0]) if i>=0 and s>0]
