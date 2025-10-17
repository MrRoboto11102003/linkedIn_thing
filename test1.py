import os
import requests
from dotenv import load_dotenv

# Load access token from .env
load_dotenv()
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")  # Put your token here

if not ACCESS_TOKEN:
    raise ValueError("Set your ACCESS_TOKEN in a .env file")

# Endpoint to get your own profile info
url = "https://api.linkedin.com/v2/me"
headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}

response = requests.get(url, headers=headers)
if response.status_code != 200:
    print("Error:", response.status_code, response.text)
else:
    data = response.json()
    urn = f"urn:li:person:{data['id']}"
    print("Your LinkedIn URN is:", urn)
