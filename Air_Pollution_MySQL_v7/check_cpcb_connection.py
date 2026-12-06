"""Safe CPCB/OGD connectivity diagnostic. Does not print your API key or URLs."""
import os
import requests

url = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
key = os.getenv("DATA_GOV_IN_API_KEY", "").strip() or os.getenv("DATAGOV_API_KEY", "").strip()
print("CPCB / OGD CONNECTIVITY CHECK")
print("API key configured:", "yes" if key else "no")
if not key:
    print('Set it in this same Anaconda Prompt: set "DATA_GOV_IN_API_KEY=YOUR_KEY"')
    raise SystemExit(2)
params = {"api-key": key, "format": "json", "offset": 0, "limit": 1,
          "filters[state]": "Telangana"}
try:
    resp = requests.get(url, params=params, timeout=(8, 25))
    print("HTTP status:", resp.status_code)
    if resp.status_code in (401, 403):
        print("Interpretation: key unauthorized, or service access blocked. Verify account/key on official portal.")
    elif resp.status_code == 429:
        print("Interpretation: rate limit; try later.")
    elif resp.status_code == 200:
        try:
            obj = resp.json()
            if isinstance(obj, dict):
                data = obj.get("records")
                print("JSON records:", len(data) if isinstance(data, list) else "missing")
                print("Total reported:", obj.get("total", "not supplied"))
                if isinstance(data, list) and data:
                    print("Available field names:", sorted(data[0].keys()))
                if not isinstance(data, list):
                    print("Response not compatible with expected records schema; check selected dataset/permissions.")
            else:
                print("Unexpected non-object JSON response")
        except ValueError:
            print("Response is not valid JSON")
    else:
        print("Non-success status. Avoid copying the full response; it might include private information.")
except requests.ConnectTimeout:
    print("Connection timed out: service or network cannot establish connection.")
except requests.ReadTimeout:
    print("Read timed out: connection started, but response did not arrive in time.")
except requests.Timeout:
    print("Request timed out.")
except requests.RequestException as exc:
    # Do not print exception text; it can contain a URL with the API key.
    print("Connection error type:", type(exc).__name__)
