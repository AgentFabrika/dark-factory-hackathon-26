FROM python:3.12-slim

WORKDIR /app

COPY counter.py server.py ./

ENV PORT=8080
EXPOSE 8080

CMD ["python3", "server.py"]
