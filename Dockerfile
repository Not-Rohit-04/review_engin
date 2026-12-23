FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app:/app/src"

EXPOSE 10000

CMD ["sh", "-c", "uvicorn review_engin.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
