FROM python:3.12-alpine
WORKDIR /app
RUN mkdir -p /app/data && chown 10001:10001 /app/data /app
COPY --chown=10001:10001 app.py planner.py ./
ENV PORT=8080 EXPOSURE_DATA_DIR=/app/data PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8080
CMD ["python","-Bu","app.py"]
