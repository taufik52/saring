#!/usr/bin/env python3
"""Saring — agen penilai kelayakan lomba/bounty (Fireworks Buildathon, Indie).

Pipeline 3 tahap open-weight lewat Fireworks Nexus bila FIREWORKS_API_KEY ada;
tanpa key, mode demo deterministik (ekstraksi regex + aturan verdict) supaya
UI/pipeline tetap bisa diuji. Stdlib saja, tanpa dependensi.
"""
import json, os, re, time, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

API_URL = os.environ.get("FIREWORKS_API_URL", "https://api.fireworks.ai/inference/v1/chat/completions")
MODELS = {  # tahap -> model open-weight (Nexus me-route; sesuaikan saat kupon aktif)
    "extract": os.environ.get("SARING_MODEL_EXTRACT", "accounts/fireworks/models/llama-v3p1-8b-instruct"),
    "judge": os.environ.get("SARING_MODEL_JUDGE", "accounts/fireworks/models/llama-v3p3-70b-instruct"),
    "summarize": os.environ.get("SARING_MODEL_SUMMARIZE", "accounts/fireworks/models/llama-v3p1-8b-instruct"),
}
RUN_LOG = os.path.join(os.path.dirname(__file__), "..", "evidence", "run-log.jsonl")

def call_model(stage, prompt):
    key = os.environ.get("FIREWORKS_API_KEY")
    if not key:
        return None
    body = json.dumps({"model": MODELS[stage], "temperature": 0.1,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    usage = data.get("usage", {})
    os.makedirs(os.path.dirname(RUN_LOG), exist_ok=True)
    with open(RUN_LOG, "a") as f:  # bukti usage, tanpa key
        f.write(json.dumps({"ts": int(t0), "stage": stage, "model": MODELS[stage],
                            "prompt_tokens": usage.get("prompt_tokens"),
                            "completion_tokens": usage.get("completion_tokens"),
                            "latency_s": round(time.time() - t0, 2)}) + "\n")
    return data["choices"][0]["message"]["content"]

# --- Mode demo deterministik -------------------------------------------------
FEE = re.compile(r"\b(entry fee|registration fee|pay to enter|deposit|bond)\b", re.I)
KYC = re.compile(r"\b(kyc|identity verification|passport|tax form)\b", re.I)
MONEY = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)\s?(k|million)?", re.I)
DATE = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d\d", re.I)
AGE = re.compile(r"\b(1[3-9]|2[0-9])\s*\+|at least (1[3-9]|2[0-9]) years", re.I)

NEGATED_FEE = re.compile(r"\b(no|without|free of)\s+(entry fee|registration fee|fee|deposit|bond|purchase)\b|\b(entry fee|registration fee|fee)\s*:\s*(none|free|\$?0)\b", re.I)

def demo_extract(text):
    text = NEGATED_FEE.sub(" ", text)
    prizes = sorted({float(m.group(1).replace(",", "")) * (1000 if (m.group(2) or "").lower() == "k" else 1)
                     for m in MONEY.finditer(text)}, reverse=True)
    return {"prizes_usd": prizes[:5], "deadlines_found": [m.group(0) for m in DATE.finditer(text)][:3],
            "fee_gate": bool(FEE.search(text)), "kyc_gate": bool(KYC.search(text)),
            "age_gate": bool(AGE.search(text))}

def demo_judge(facts, profile_age=27):
    flags = []
    if facts["fee_gate"]: flags.append("Ada gerbang bayar (fee/bond/deposit) — skip sesuai aturan bayar=skip.")
    if facts["kyc_gate"]: flags.append("KYC/verifikasi identitas wajib — gerbang tangan sendiri saat payout.")
    verdict = "SKIP" if facts["fee_gate"] else "LAYAK DICOBA"
    return {"verdict": verdict, "flags": flags}

def run_pipeline(text):
    stages = []
    out = call_model("extract", f"Extract prizes, deadline, eligibility, fees, KYC, IP terms as JSON:\n{text[:6000]}")
    facts = json.loads(out) if out else demo_extract(text)
    stages.append({"stage": "extract", "model": MODELS["extract"], "mode": "nexus" if out else "demo"})
    out = call_model("judge", f"Judge eligibility for a 27-year-old in Indonesia, no-fee rule. Facts: {json.dumps(facts)}")
    judged = {"verdict": out, "flags": []} if out else demo_judge(facts)
    stages.append({"stage": "judge", "model": MODELS["judge"], "mode": "nexus" if out else "demo"})
    summary = call_model("summarize", f"Summarize verdict + next steps in Indonesian: {json.dumps(judged)}") \
        or f"Verdict: {judged['verdict']}. " + (" ".join(judged["flags"]) or "Tidak ada gerbang tersembunyi terdeteksi.")
    stages.append({"stage": "summarize", "model": MODELS["summarize"], "mode": "nexus" if os.environ.get("FIREWORKS_API_KEY") else "demo"})
    return {"facts": facts, "judged": judged, "summary": summary, "stages": stages}

PAGE = """<!doctype html><meta charset=utf-8><title>Saring</title>
<body style="font-family:system-ui;max-width:760px;margin:40px auto;padding:0 16px">
<h1>Saring</h1><p>Paste teks aturan lomba/bounty, dapat verdict kelayakan + gerbang tersembunyi.</p>
<textarea id=t rows=12 style="width:100%"></textarea><br>
<button onclick="go()">Nilai kelayakan</button><pre id=o></pre>
<script>async function go(){o.textContent='Menilai...';
let r=await fetch('/api/judge',{method:'POST',body:JSON.stringify({text:t.value})});
o.textContent=JSON.stringify(await r.json(),null,2)}</script>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
        self.wfile.write(PAGE.encode())
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        text = json.loads(self.rfile.read(n) or b"{}").get("text", "")
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps(run_pipeline(text), ensure_ascii=False).encode())
    def log_message(self, *a): pass

if __name__ == "__main__":
    print("Saring di http://127.0.0.1:8765", "(Nexus)" if os.environ.get("FIREWORKS_API_KEY") else "(demo)")
    HTTPServer(("127.0.0.1", 8765), H).serve_forever()
