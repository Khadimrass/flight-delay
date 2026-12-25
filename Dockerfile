# 1. Le site React (TypeScript, Vite, Tailwind)
FROM node:22-slim AS front
WORKDIR /front
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. L'API Python, qui sert aussi le site construit
FROM python:3.12-slim

# libgomp : nécessaire à LightGBM
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
COPY flightdelay ./flightdelay
RUN pip install --no-cache-dir ".[api]"

# Le modèle et le mois de démo sont publiés par le workflow « Données et modèle ».
# Cette copie sert de secours : au démarrage, l'API prend le modèle de la release s'il est plus récent.
ARG ARTIFACTS_URL=https://github.com/Khadimrass/flight-delay/releases/download/model-latest/model-artifacts.tar.gz
RUN mkdir -p artifacts && python -c "import urllib.request,sys; urllib.request.urlretrieve(sys.argv[1], 'a.tgz')" "$ARTIFACTS_URL" \
    && tar -xzf a.tgz -C artifacts && rm a.tgz

COPY api ./api
COPY --from=front /front/dist ./frontend/dist

# MALLOC_ARENA_MAX : moins de mémoire réservée par fil d'exécution (l'instance gratuite n'a que 512 Mo)
ENV MALLOC_ARENA_MAX=2 ARTIFACTS_DIR=/app/artifacts WEB_DIR=/app/frontend/dist \
    MODEL_RELEASE_URL=https://github.com/Khadimrass/flight-delay/releases/download/model-latest \
    MODEL_RELEASE_URL_BR=https://github.com/Khadimrass/flight-delay/releases/download/model-br-latest
EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
