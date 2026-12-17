FROM python:3.12-alpine

WORKDIR /app
COPY app.py mapping.json ./
COPY static ./static

ENV DATA_DIR=/data \
    PORT=8090 \
    PYTHONUNBUFFERED=1

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
  CMD wget -qO- http://127.0.0.1:8090/api/health >/dev/null 2>&1 || exit 1

CMD ["python3", "app.py"]
