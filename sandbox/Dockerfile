FROM python:3.12-slim

# deterministic-ish: fixed deps + no cache
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /work

# Minimal OS deps (optional but useful)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Non-root user for safety
RUN useradd -m sandboxuser
USER sandboxuser

CMD ["python", "-c", "print('dalal-sandbox ready')"]
