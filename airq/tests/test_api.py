"""Run against a live server:  python tests/test_api.py http://127.0.0.1:8000"""
import sys, requests
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
def check(name, cond): print(("PASS " if cond else "FAIL ") + name); assert cond, name
check("health", requests.get(B + "/health").json() == {"status": "ok"})
check("model-info", "model" in requests.get(B + "/model-info").json())
check("ui served", "<title>CO Forecast" in requests.get(B + "/").text)
s = requests.get(B + "/sample", params={"seed": 7}).json()
p = {"timestamp": s["timestamp"], "co_history": s["co_history"], "prev_hour": s["prev_hour"]}
r = requests.post(B + "/predict", json=p); check("predict 200", r.status_code == 200)
y = r.json()["predicted_CO_mg_m3"]; check("prediction in plausible range", 0 <= y <= 15)
r = requests.post(B + "/anomaly-check", json={**p, "actual": s["actual_CO"]}); check("anomaly 200", r.status_code == 200 and "robust_z" in r.json())
r = requests.post(B + "/anomaly-check", json={**p, "actual": y + 10}); check("big residual flagged", r.json()["is_anomaly"] and r.json()["severity"] in ("high", "extreme"))
r = requests.post(B + "/anomaly-check", json={**p, "actual": y}); check("matching actual is normal", not r.json()["is_anomaly"])
r = requests.post(B + "/predict", json={**p, "co_history": p["co_history"][:3]}); check("too-short history -> 422", r.status_code == 422)
r = requests.post(B + "/predict", json={**p, "co_history": [None] * 12}); check("all-missing history -> 422", r.status_code == 422)
bad = dict(p["prev_hour"]); bad.pop("T"); r = requests.post(B + "/predict", json={**p, "prev_hour": bad}); check("missing sensor -> 422", r.status_code == 422)
print("ALL TESTS PASSED")
