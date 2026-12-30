# Stage 1: Build upgraded Next.js UI (static export for single-service Render deploy)
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend-next
COPY frontend-next/package*.json ./
RUN npm ci
COPY frontend-next/ ./
ENV STATIC_EXPORT=1
RUN npm run build

# Stage 2: FastAPI backend + serve built Next.js UI
FROM python:3.12-slim
WORKDIR /app/backend

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-builder /app/frontend-next/out /app/frontend/dist

EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
