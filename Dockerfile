
FROM python:3.12-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV UV_PYTHON_DOWNLOADS=0
ENV UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md .python-version ./

COPY src/ ./src/

COPY app.py .
COPY ingestion_tp5.py .
COPY chargement_tp6.py .
COPY ajouter_coordonnees_tp6.py .

RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH"

RUN mkdir -p donnees/brut journaux

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
