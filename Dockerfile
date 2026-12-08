FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY assets ./assets
COPY data ./data
COPY src ./src
# Cloud Run Job args pick the task: "posts" (11:00 image posts) or "reel" (14:00 love Reel)
ENTRYPOINT ["python", "-m", "src.main"]
CMD ["posts"]
