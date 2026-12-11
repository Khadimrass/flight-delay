FROM python:3.12-slim

# libgomp : nécessaire à LightGBM
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
COPY flightdelay ./flightdelay
RUN pip install --no-cache-dir ".[api]"

# Le modèle et le mois de démo sont publiés par le workflow « Données et modèle »
ARG ARTIFACTS_URL=https://github.com/Khadimrass/flight-delay/releases/download/model-latest/model-artifacts.tar.gz
RUN mkdir -p artifacts && python -c "import urllib.request,sys; urllib.request.urlretrieve(sys.argv[1], 'a.tgz')" "$ARTIFACTS_URL" \
    && tar -xzf a.tgz -C artifacts && rm a.tgz

COPY api ./api
COPY web ./web

ENV ARTIFACTS_DIR=/app/artifacts
EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
