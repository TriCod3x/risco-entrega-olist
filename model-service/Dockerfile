# Build a partir da RAIZ do repositório (precisa de ml/olist_features.py e ml/explicacao.py):
#   docker build -f model-service/Dockerfile -t model-service .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY model-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Fonte única: os módulos do Pipeline vêm de ml/ (o model.joblib referencia olist_features)
COPY ml/olist_features.py ml/explicacao.py ./
COPY model-service/app ./app
COPY model-service/artifacts ./artifacts

# Não roda como root
RUN useradd --system --uid 10001 servico && chown -R servico /app
USER servico

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
