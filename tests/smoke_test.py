"""
End-to-end check of a running system: login, stock rules, kiosk scan, deletes, faces.

    python tests/smoke_test.py [face_photo_1.jpg face_photo_2_same_person.jpg]

Reads passwords from ../.env. Creates records whose names start with "smoke-";
records with history are kept, because the system never deletes history.
With two photos of the same person it also checks face registration and recognition.
"""
import os
import sys
import time
import uuid
from datetime import datetime, timedelta
from urllib.parse import quote

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def env(name):
    with open(os.path.join(ROOT, ".env"), encoding="utf-8-sig") as f:
        for line in f:
            if line.startswith(f"{name}="):
                return line.split("=", 1)[1].strip()
    return None


API = os.getenv("API_URL") or f"http://localhost:{os.getenv('ARSENAL_API_PORT') or env('ARSENAL_API_PORT') or '8000'}"


passed = failed = 0


def check(label, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed += 1
        print(f"  FAIL  {label}  {detail}")


def main():
    tag = f"smoke-{int(time.time())}"
    kiosk = {"X-API-Key": env("KIOSK_API_KEY")}

    print("Auth")
    r = requests.get(f"{API}/health")
    check("health is public", r.status_code == 200)
    auth_required = r.json().get("auth_required", True)
    if auth_required:
        check("data needs login", requests.get(f"{API}/items").status_code == 401)
        r = requests.post(f"{API}/login", json={"username": "admin", "password": "wrong"})
        check("wrong password refused", r.status_code == 401)
        r = requests.post(f"{API}/login", json={"username": "admin", "password": "pássword"})
        check("non-ASCII wrong password refused", r.status_code == 401)
        r = requests.post(f"{API}/login", json={"username": env("ADMIN_USERNAME") or "admin",
                                                "password": env("ADMIN_PASSWORD")})
        check("admin login works", r.status_code == 200, r.text)
        admin = {"Authorization": f"Bearer {r.json()['token']}"}
        check("kiosk key cannot use admin pages", requests.get(f"{API}/items", headers=kiosk).status_code == 403)
        check("bad kiosk key refused",
              requests.post(f"{API}/scan", headers={"X-API-Key": "nope"},
                            json={"user_id": 1, "serial_number": "x", "scan_id": str(uuid.uuid4())}).status_code == 401)
    else:
        print("  (login is off: AUTH_REQUIRED=false)")
        check("data open without login", requests.get(f"{API}/items").status_code == 200)
        admin = {}

    print("Setup")
    t = requests.post(f"{API}/types", headers=admin, json={"name": f"{tag}-rifle"}).json()
    serial = f"{tag}-SN1"
    r = requests.post(f"{API}/items", headers=admin, json={"serial_number": serial, "type_id": t["id"]})
    check("item created, stock 1", r.status_code == 200 and r.json()["new_type_quantity"] == 1, r.text)
    a = requests.post(f"{API}/users", headers=admin, json={"username": f"{tag}-a", "full_name": "Smoke A"}).json()
    b = requests.post(f"{API}/users", headers=admin, json={"username": f"{tag}-b", "full_name": "Smoke B"}).json()

    def type_qty():
        return next(x for x in requests.get(f"{API}/types", headers=admin).json() if x["id"] == t["id"])

    def item():
        return requests.get(f"{API}/items/{serial}", headers=admin).json()

    def duration_is(hours):
        checked_out = item()
        return (datetime.fromisoformat(checked_out["due_at"]) - datetime.fromisoformat(checked_out["taken_at"])
                == timedelta(hours=hours) and not checked_out["overdue"] and checked_out["checked_out_seconds"] >= 0)

    print("Item tracking")
    take_a = {"user_id": a["id"], "serial_number": serial}
    r = requests.post(f"{API}/take", headers=admin, json=take_a)
    check("a checkout requires a duration", r.status_code == 422, r.text)
    r = requests.post(f"{API}/take", headers=admin, json={**take_a, "checkout_hours": 8})
    check("a checkout refuses an unsupported duration", r.status_code == 422, r.text)
    r = requests.post(f"{API}/take", headers=admin, json={**take_a, "checkout_hours": 6})
    check("A takes item", r.status_code == 200, r.text)
    check("six-hour checkout records its deadline and elapsed time", duration_is(6))
    check("item shows A as holder", item()["holder_user_id"] == a["id"] and item()["status"] == "out")
    check("stock 0 in armory, 1 total", type_qty()["quantity"] == 0 and type_qty()["total"] == 1)
    r = requests.post(f"{API}/take", headers=admin, json={"user_id": b["id"], "serial_number": serial, "checkout_hours": 12})
    check("B cannot take an item A holds", r.status_code == 409, r.text)
    r = requests.post(f"{API}/take", headers=admin, json={**take_a, "checkout_hours": 6, "qty": 5})
    check("qty other than 1 refused", r.status_code == 400, r.text)

    print("Kiosk scan")
    scan_b = {"user_id": b["id"], "serial_number": serial}
    r = requests.post(f"{API}/scan", headers=kiosk, json=scan_b)
    check("kiosk scan requires a retry ID", r.status_code == 422, r.text)
    r = requests.post(f"{API}/scan", headers=kiosk, json={**scan_b, "scan_id": str(uuid.uuid4())})
    check("kiosk: B scanning A's item is refused", r.status_code == 409, r.text)
    return_scan = {"user_id": a["id"], "serial_number": serial, "scan_id": str(uuid.uuid4())}
    r = requests.post(f"{API}/scan", headers=kiosk, json=return_scan)
    check("kiosk: A scanning own item returns it", r.status_code == 200 and r.json()["action"] == "return", r.text)
    check("return clears the deadline and elapsed time",
          item()["due_at"] is None and item()["checked_out_seconds"] is None and not item()["overdue"])
    replay = requests.post(f"{API}/scan", headers=kiosk, json=return_scan)
    check("retry returns the same transaction", replay.status_code == 200 and replay.json() == r.json(), replay.text)
    conflict = requests.post(f"{API}/scan", headers=kiosk, json={**return_scan, "user_id": b["id"]})
    check("scan ID cannot be reused for a different payload", conflict.status_code == 409, conflict.text)
    check("stock back to 1", type_qty()["quantity"] == 1)
    take_scan = {**return_scan, "scan_id": str(uuid.uuid4())}
    r = requests.post(f"{API}/scan", headers=kiosk, json=take_scan)
    check("kiosk prompts for a duration without taking an item",
          r.status_code == 422 and r.json()["detail"]["code"] == "checkout_duration_required"
          and item()["status"] == "in", r.text)
    take_scan["checkout_hours"] = 12
    r = requests.post(f"{API}/scan", headers=kiosk, json=take_scan)
    check("kiosk: scanning an armory item takes it", r.status_code == 200 and r.json()["action"] == "take", r.text)
    check("kiosk records the twelve-hour deadline", duration_is(12))
    original_deadline = item()["due_at"]
    replay = requests.post(f"{API}/scan", headers=kiosk, json=take_scan)
    check("retrying a timed checkout preserves the transaction and deadline",
          replay.status_code == 200 and replay.json() == r.json() and item()["due_at"] == original_deadline)
    race = requests.post(f"{API}/scan", headers=kiosk, json={**take_scan, "scan_id": str(uuid.uuid4())})
    check("an explicit checkout never becomes a return",
          race.status_code == 409 and item()["status"] == "out", race.text)

    print("Returns")
    r = requests.post(f"{API}/return", headers=admin, json={"user_id": b["id"], "serial_number": serial})
    check("B can return for A, noted", r.status_code == 200 and "on behalf of Smoke A" in (r.json()["note"] or ""), r.text)
    r = requests.post(f"{API}/return", headers=admin, json={"user_id": a["id"], "serial_number": serial})
    check("cannot return an item already in the armory", r.status_code == 409, r.text)
    check("stock never exceeds item count", type_qty()["quantity"] == 1)

    print("Deletes")
    check("item with history kept", requests.delete(f"{API}/items/{serial}", headers=admin).status_code == 409)
    check("type with items kept", requests.delete(f"{API}/types/{t['id']}", headers=admin).status_code == 409)
    check("user with history kept", requests.delete(f"{API}/users/{a['id']}", headers=admin).status_code == 409)
    spare = f"{tag}-SN2"
    requests.post(f"{API}/items", headers=admin, json={"serial_number": spare, "type_id": t["id"]})
    check("unused item deleted", requests.delete(f"{API}/items/{spare}", headers=admin).status_code == 200)
    check("stock adjusted after delete", type_qty()["quantity"] == 1 and type_qty()["total"] == 1)
    c = requests.post(f"{API}/users", headers=admin, json={"username": f"{tag}-c"}).json()
    check("unused user deleted", requests.delete(f"{API}/users/{c['id']}", headers=admin).status_code == 200)
    r = requests.patch(f"{API}/users/{b['id']}", headers=admin, json={"full_name": "Smoke B Renamed"})
    check("user renamed", r.status_code == 200 and r.json()["full_name"] == "Smoke B Renamed", r.text)

    print("Validation")
    for endpoint, data in (("users", {"username": "  "}), ("types", {"name": "  "}),
                           ("items", {"serial_number": " ", "type_id": t["id"]}),
                           ("items", {"serial_number": "x" * 129, "type_id": t["id"]})):
        r = requests.post(f"{API}/{endpoint}", headers=admin, json=data)
        check(f"invalid {endpoint} input rejected", r.status_code == 422, r.text)
    r = requests.patch(f"{API}/users/{b['id']}", headers=admin, json={"full_name": "x" * 257})
    check("oversized full name rejected", r.status_code == 422, r.text)
    slash_serial = f"{tag}/spare"
    r = requests.post(f"{API}/items", headers=admin, json={"serial_number": slash_serial, "type_id": t["id"]})
    slash_url = f"{API}/items/{quote(slash_serial, safe='')}"
    check("slash serial can be created and read",
          r.status_code == 200 and requests.get(slash_url, headers=admin).status_code == 200, r.text)
    check("slash serial can be deleted", requests.delete(slash_url, headers=admin).status_code == 200)

    print("Transactions")
    txs = requests.get(f"{API}/transactions/search", headers=admin, params={"sku": serial}).json()
    check("history has 4 entries for the item", len(txs) == 4, str(len(txs)))

    print("Faces")
    for embedding in ([1.0, 0.0], [0.0] * 512, ["NaN"] * 512):
        r = requests.post(f"{API}/users/{b['id']}/face_embedding", headers=admin, json={"embedding": embedding})
        check("malformed face embedding rejected", r.status_code == 422)
    blank = open(os.path.join(ROOT, "user_qr.png"), "rb").read()  # a QR code: no face in it
    r = requests.post(f"{API}/users/with_photo", headers=admin,
                      data={"username": f"{tag}-no-face", "full_name": "No Face"},
                      files={"file": ("qr.png", blank, "image/png")})
    check("new user with no face photo refused", r.status_code == 400, r.text)
    users = requests.get(f"{API}/users", headers=admin).json()
    check("rejected face photo does not create a user",
          all(u["username"] != f"{tag}-no-face" for u in users))
    r = requests.post(f"{API}/users/{b['id']}/upload_reference", headers=admin,
                      data={"update_name": "true", "full_name": "Name from failed edit"},
                      files={"file": ("qr.png", blank, "image/png")})
    check("photo without a face refused", r.status_code == 400, r.text)
    users = requests.get(f"{API}/users", headers=admin).json()
    check("failed photo edit preserves name",
          next(u for u in users if u["id"] == b["id"])["full_name"] == "Smoke B Renamed")
    r = requests.post(f"{API}/recognize_image", headers=kiosk, files={"file": ("qr.png", blank, "image/png")})
    check("kiosk: no face -> not recognised", r.status_code == 200 and r.json()["face_found"] is False, r.text)

    if len(sys.argv) >= 3:
        photo1, photo2 = (open(p, "rb").read() for p in sys.argv[1:3])
        r = requests.post(f"{API}/users/{a['id']}/upload_reference", headers=admin,
                          files={"file": ("p1.jpg", photo1, "image/jpeg")}, timeout=120)
        check("face photo accepted", r.status_code == 200 and r.json()["has_face"], r.text)
        users = requests.get(f"{API}/users", headers=admin).json()
        ua = next(u for u in users if u["id"] == a["id"])
        check("user shows face registered + photo link", ua["has_face"] and ua["image_url"])
        if ua["image_url"]:
            response = requests.get(ua["image_url"])
            check("photo link returns the original file", response.status_code == 200 and response.content == photo1)
            response = requests.get(ua["image_url"] + "invalid")
            check("tampered photo link refused", response.status_code == 403)
        r = requests.post(f"{API}/recognize_image", headers=kiosk,
                          files={"file": ("p2.jpg", photo2, "image/jpeg")}, timeout=120)
        check("kiosk recognises a different photo of the same person",
              r.status_code == 200 and r.json()["user_id"] == a["id"], r.text)
        r = requests.post(f"{API}/users/{b['id']}/upload_reference", headers=admin,
                          files={"file": ("p2.jpg", photo2, "image/jpeg")}, timeout=120)
        check("same face cannot be registered to a second user", r.status_code == 409, r.text)
        r = requests.post(f"{API}/users/{a['id']}/upload_reference", headers=admin,
                          data={"update_name": "true", "full_name": ""},
                          files={"file": ("p2.jpg", photo2, "image/jpeg")}, timeout=120)
        check("a user can replace their own face photo", r.status_code == 200, r.text)
        users = requests.get(f"{API}/users", headers=admin).json()
        check("photo and name change apply together",
              next(u for u in users if u["id"] == a["id"])["full_name"] is None)
    else:
        print("  (skipped face match: pass two photos of one person to test it)")

    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
