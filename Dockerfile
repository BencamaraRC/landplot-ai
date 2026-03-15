# Stage 1: Build frontend
FROM node:20-slim AS frontend-build
ARG VITE_MAPBOX_TOKEN
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
RUN echo "VITE_MAPBOX_TOKEN=${VITE_MAPBOX_TOKEN}" > .env && npm run build

# Stage 2: Python backend + serve frontend static files
FROM python:3.12-slim
WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./

# Copy built frontend into /app/static
COPY --from=frontend-build /app/frontend/dist ./static

EXPOSE 8080
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
