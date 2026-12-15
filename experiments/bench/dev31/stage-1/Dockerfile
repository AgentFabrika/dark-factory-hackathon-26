FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY exposure /app/exposure

RUN mkdir -p /app/data

EXPOSE 8080

CMD ["python", "-m", "exposure.server"]
