FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV PORT=8000
ENV DATA_DIR=/app/data
EXPOSE 8000

CMD ["python3", "serve.py"]
