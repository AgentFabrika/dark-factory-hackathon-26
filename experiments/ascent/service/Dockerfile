FROM python:3.12-slim
WORKDIR /app
COPY *.py ./
COPY exposure/ ./exposure/
USER 10001:10001
ENV PORT=8080 DATA_DIR=/data
CMD ["python","-B","-u","app.py"]
