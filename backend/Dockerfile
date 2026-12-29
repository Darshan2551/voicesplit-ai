FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home studio
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY voicesplit/ ./voicesplit/
USER studio
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn voicesplit.api:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log"]
