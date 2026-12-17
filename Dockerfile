FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common/ common/
COPY m01/ m01/
COPY m02/ m02/
COPY m03/ m03/
COPY benchmark/ benchmark/
COPY tests/ tests/

# uid 1000 matches the usual host user, so files written to ./results stay owned by them
RUN useradd --create-home --uid 1000 app && mkdir results && chown app results
USER app
