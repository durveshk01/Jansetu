FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
ARG INSTALL_CHAIN=false
COPY backend/requirements-chain.txt ./requirements-chain.txt
RUN if [ "$INSTALL_CHAIN" = true ]; then pip install --no-cache-dir -r requirements-chain.txt; fi
COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
COPY backend/migrations ./migrations
COPY backend/ml ./ml
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
