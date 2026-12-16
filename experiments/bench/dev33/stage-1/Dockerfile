FROM python:3.12-slim

WORKDIR /app

COPY app.py /app/app.py
COPY exposure /app/exposure

ENV PORT=8080
ENV DATA_DIR=/data
RUN mkdir -p /data

EXPOSE 8080
CMD ["python3", "app.py"]
