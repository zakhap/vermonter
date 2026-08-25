"""Decrypt Amtrak's Track-A-Train feed. Constants are recoverable from the public map JS."""
import base64, hashlib, json, urllib.request
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

PUBLIC_KEY = "69af143c-e8cf-47f8-bf09-fc1f61e5cc33"
SALT   = bytes.fromhex("9a3686ac")
IV     = bytes.fromhex("c6eb2f7f5c4740c1a2f708fefd947d39")
MASTER = 88
URL    = "https://maps.amtrak.com/services/MapDataService/trains/getTrainsData"

def _dec(b64, password):
    key = hashlib.pbkdf2_hmac("sha1", password.encode(), SALT, 1000, 16)
    return unpad(AES.new(key, AES.MODE_CBC, IV).decrypt(base64.b64decode(b64)), 16).decode("utf-8", "replace")

def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "vermonter-research/0.1"})
    data = urllib.request.urlopen(req, timeout=30).read().decode()
    priv = _dec(data[-MASTER:], PUBLIC_KEY).split("|")[0]
    return json.loads(_dec(data[:-MASTER], priv))

def stops(props):
    for k, v in props.items():
        if k.startswith("Station") and isinstance(v, str) and v.strip().startswith("{"):
            try: yield json.loads(v)
            except ValueError: pass
