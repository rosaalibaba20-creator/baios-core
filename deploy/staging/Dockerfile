FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN python -m pip install --no-cache-dir .
COPY deploy/staging/start.py ./start.py
USER 10001:10001
CMD ["python", "/app/start.py"]
