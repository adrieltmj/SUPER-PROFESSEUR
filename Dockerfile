FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY super_professeur ./super_professeur
RUN pip install --no-cache-dir . && useradd --create-home appuser && mkdir /data && chown appuser:appuser /data
USER appuser
ENV SP_DATABASE=/data/super-professeur.sqlite3
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=2)"
CMD ["uvicorn", "super_professeur.main:app", "--host", "0.0.0.0", "--port", "8000"]
