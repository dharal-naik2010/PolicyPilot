FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

COPY policypilot/ policypilot/
COPY app.py .
COPY pages/ pages/
COPY evals/results/ evals/results/
COPY data/embeddings_cache.json data/README.md data/
COPY .streamlit/ .streamlit/

RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8501
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"
# GEMINI_API_KEY is passed at runtime: docker run -e GEMINI_API_KEY=... -p 8501:8501 policypilot
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
