import requests

BASE = "http://127.0.0.1:8000"
print("Health:", requests.get(f"{BASE}/health", timeout=5).json())
login = requests.post(f"{BASE}/v1/auth/token",
                      data={"username": "admin", "password": "AdminPass123!"}, timeout=5)
login.raise_for_status()
headers = {"Authorization": f"Bearer {login.json()['access_token']}", "X-API-Key": "orbit-dev-key"}
print("Readiness:", requests.get(f"{BASE}/ready", timeout=5).json())
print("Questions:", requests.get(f"{BASE}/v1/questions", headers=headers, timeout=5).status_code)
