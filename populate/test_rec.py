import random
import numpy as np
import requests
from deepface import DeepFace
from sklearn.datasets import fetch_lfw_people

import os

API_URL = os.getenv("API_URL", "http://localhost:8000")


def kiosk_headers():
    """The kiosk key, from the environment or the project's .env file."""
    key = os.getenv("KIOSK_API_KEY")
    if not key:
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
        with open(env_path, encoding="utf-8-sig") as f:
            for line in f:
                if line.startswith("KIOSK_API_KEY="):
                    key = line.split("=", 1)[1].strip()
    return {"X-API-Key": key or ""}

def get_embedding(img_rgb):
    # DeepFace expects BGR or RGB depending on backend;
    # we pass the numpy array directly.
    reps = DeepFace.represent(
        img_path=img_rgb,
        model_name="Facenet512",
        detector_backend="retinaface",
        enforce_detection=True
    )
    return reps[0]["embedding"]

def main():
    lfw = fetch_lfw_people(color=True, resize=0.5, min_faces_per_person=2)
    images = lfw.images
    target = lfw.target
    target_names = lfw.target_names

    # randomly sample 20 images to test recognition
    idxs = random.sample(range(len(images)), 20)

    for i in idxs:
        person_idx = int(target[i])
        person_name = target_names[person_idx].decode("utf-8") \
            if isinstance(target_names[person_idx], bytes) \
            else target_names[person_idx]
        display_name = f"LFW_{person_name.replace(' ', '_')}_{person_idx}"

        img = images[i]
        img_uint8 = (img / img.max() * 255).astype("uint8") if img.dtype != "uint8" else img

        try:
            emb = get_embedding(img_uint8)
        except Exception as e:
            print(f"Embedding failed for {display_name}: {e}")
            continue

        payload = {"embedding": emb}
        try:
            res = requests.post(f"{API_URL}/recognize", json=payload, headers=kiosk_headers(), timeout=20)
            data = res.json()
        except Exception as e:
            print(f"/recognize failed for {display_name}: {e}")
            continue

        print("---")
        print("Query person:", display_name)
        print("Recognized:", data.get("recognized"))
        print("Matched user_id:", data.get("user_id"))
        print("Matched username:", data.get("username") or data.get("full_name"))
        print("Distance:", data.get("distance"))

if __name__ == "__main__":
    main()
