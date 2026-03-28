FROM python:3.12-slim AS builder
WORKDIR /app
COPY pyproject.toml .
COPY src/ src/
RUN pip install --no-cache-dir -e .

FROM python:3.12-slim
WORKDIR /app
RUN apt update && apt-get install -y curl
RUN useradd --create-home appuser
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin/eve /usr/local/bin/eve
COPY src/ src/
RUN mkdir -p tokens && chown appuser:appuser tokens
USER appuser
ENTRYPOINT ["eve"]
