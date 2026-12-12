FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY super_professeur ./super_professeur
RUN pip install --no-cache-dir . && useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "super_professeur.main:app", "--host", "0.0.0.0", "--port", "8000"]
