import io
import cv2
import requests
from sklearn.datasets import fetch_lfw_people

import os

API_URL = os.getenv("API_URL", "http://localhost:8000")  # adjust if backend is on another host


def read_env(name):
    """Value from the environment, else from the project's .env file."""
    if os.getenv(name):
        return os.getenv(name)
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
    with open(env_path, encoding="utf-8-sig") as f:
        for line in f:
            if line.startswith(f"{name}="):
                return line.split("=", 1)[1].strip()
    return None


def login():
    if not requests.get(f"{API_URL}/health", timeout=10).json().get("auth_required"):
        return {}  # login is off
    resp = requests.post(f"{API_URL}/login", json={
        "username": read_env("ADMIN_USERNAME") or "admin",
        "password": read_env("ADMIN_PASSWORD"),
    }, timeout=10)
    resp.raise_for_status()
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def main():
    headers = login()
    # Load LFW dataset (downloads automatically on first run)
    # min_faces_per_person=2 ensures at least 2 photos per identity
    lfw = fetch_lfw_people(color=True, resize=0.5, min_faces_per_person=2)
    images = lfw.images        # shape: (n_samples, h, w, 3)
    target = lfw.target        # person index
    target_names = lfw.target_names

    print(f"Loaded {len(images)} images of {len(target_names)} people")

    # We’ll enroll at most 300 users
    max_users = 300
    enrolled_ids = set()
    count = 0

    for i in range(len(images)):
        person_idx = int(target[i])
        if person_idx in enrolled_ids:
            continue

        # Build a display name from LFW label
        person_name = target_names[person_idx].decode("utf-8") \
            if isinstance(target_names[person_idx], bytes) \
            else target_names[person_idx]

        display_name = f"LFW_{person_name.replace(' ', '_')}_{person_idx}"

        img = images[i]  # float64 0–255 or 0–1 depending on version
        # Convert to uint8 if needed
        if img.dtype != "uint8":
            img_uint8 = (img / img.max() * 255).astype("uint8")
        else:
            img_uint8 = img

        # Ensure BGR for JPEG encode (scikit-learn returns RGB)
        img_bgr = cv2.cvtColor(img_uint8, cv2.COLOR_RGB2BGR)

        # Encode as JPEG in memory
        ok, buf = cv2.imencode(".jpg", img_bgr)
        if not ok:
            print(f"Failed to encode image for {display_name}, skipping")
            continue

        file_bytes = io.BytesIO(buf.tobytes())

        files = {
            "file": ("lfw.jpg", file_bytes, "image/jpeg")
        }

        params = {
            "name": display_name  # backend /register will create a new user
            # user_id omitted => creates new user with this name
        }

        try:
            resp = requests.post(f"{API_URL}/register", params=params, files=files, headers=headers, timeout=60)
            if resp.status_code == 200:
                data = resp.json()
                print(f"[{count+1}] Registered user_id={data['user_id']} name={display_name}")
                enrolled_ids.add(person_idx)
                count += 1
            else:
                print(f"Register failed ({resp.status_code}) for {display_name}: {resp.text}")
        except Exception as e:
            print(f"Error for {display_name}: {e}")

        if count >= max_users:
            break

    print(f"Done. Enrolled {count} users.")

if __name__ == "__main__":
    main()
