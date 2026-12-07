FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    TAKHARRUJ_DB=/data/takharruj.db TAKHARRUJ_UPLOADS=/data/uploads

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY templates ./templates
COPY static ./static

RUN useradd -m appuser && mkdir -p /data/uploads && chown -R appuser /data
USER appuser
VOLUME /data
EXPOSE 8000

CMD ["gunicorn", "-b", "0.0.0.0:8000", "-w", "2", "app:app"]
