FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Le moteur d'extraction vient du projet facture-extractor
ARG EXTRACTEUR_REPO=https://github.com/DrissAC/facture-extractor.git
RUN git clone --depth 1 "$EXTRACTEUR_REPO" /opt/facture-extractor
ENV PYTHONPATH=/opt/facture-extractor

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py registre.py ./

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
