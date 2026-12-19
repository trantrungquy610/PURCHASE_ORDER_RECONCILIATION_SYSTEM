FROM node:22-alpine AS ui
WORKDIR /build
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY src/frontend src/frontend
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
ENV OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/backend src/backend
COPY --from=ui /build/dist dist
USER 10001
CMD ["python","-m","uvicorn","src.backend.api.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
