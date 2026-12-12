# Build from the project root:  docker build -f docker/Dockerfile -t cloudfence-ai .
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV CLOUDFENCE_DB=/data/cloudfence.db
VOLUME /data
EXPOSE 8000
CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8000"]
