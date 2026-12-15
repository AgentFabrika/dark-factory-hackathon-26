FROM python:3.12-slim

WORKDIR /app

COPY app.py versions.py planning.py /app/
COPY exposure /app/exposure/

ENV PORT=8080
ENV DATA_DIR=/app/data
RUN mkdir -p /app/data

EXPOSE 8080

CMD ["python", "-u", "app.py"]
