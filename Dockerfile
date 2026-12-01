FROM node:24-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    if [ -r /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim AS app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    if [ -r /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 campus
COPY --chown=10001:10001 backend/campus_dining/ ./campus_dining/
COPY --from=frontend --chown=10001:10001 /app/frontend/dist /app/frontend/dist
ENV APP_STATIC_DIR=/app/frontend/dist
USER campus
EXPOSE 8080
CMD ["waitress-serve", "--listen=0.0.0.0:8080", "--call", "campus_dining:create_app"]
