# MediVoice container image (CPU).  Build and run:
#   docker build -t medivoice .
#   docker run -p 5000:5000 -v medivoice-data:/app/instance -v medivoice-models:/root/.cache/huggingface medivoice
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WHISPER_DEVICE=cpu
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY medivoice ./medivoice
COPY run.py .

# patient data, keys and the database live in a volume, never in the image
VOLUME ["/app/instance"]
EXPOSE 5000
CMD ["python", "run.py", "--host", "0.0.0.0", "--port", "5000"]
