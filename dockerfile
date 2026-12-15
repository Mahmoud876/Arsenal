FROM python:3.11-slim

WORKDIR /app

# OpenCV system libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download the face models at build time, so the API works without internet.
RUN python -c "import numpy as np; from deepface import DeepFace; \
DeepFace.represent(np.zeros((224, 224, 3), np.uint8), model_name='Facenet512', \
detector_backend='retinaface', enforce_detection=False); print('face models ready')"

COPY main.py .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
