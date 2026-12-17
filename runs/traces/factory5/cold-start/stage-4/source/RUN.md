# Exposure stage 4

Run from this directory. Mount a writable data directory for uid 10001 to retain data across container replacement.

    docker build -t exposure-4 .
    docker run -p 127.0.0.1:8080:8080 -e PORT=8080 exposure-4
