import requests
from requests.auth import HTTPBasicAuth

GATEWAY_IP = "10.147.103.177"
GATEWAY_PORT = "8080"
USERNAME = "sms"
PASSWORD = "troiCfC2"

url = f"http://{GATEWAY_IP}:{GATEWAY_PORT}/message"

response = requests.post(
    url,
    json={
        "textMessage": {"text": "Test message from PC amma"},
        "phoneNumbers": ["+919787551639"]   # put your real test number here
    },
    auth=HTTPBasicAuth(USERNAME, PASSWORD),
    timeout=10
)

print("Status code:", response.status_code)
print("Response:", response.text)