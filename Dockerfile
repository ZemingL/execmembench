FROM python:3.11-slim

WORKDIR /workspace
RUN apt-get update && apt-get install -y --no-install-recommends make && rm -rf /var/lib/apt/lists/*

COPY requirements.txt README.md artifact_manifest.json Makefile LICENSE CITATION.cff ./
COPY scripts ./scripts
COPY papers ./papers
COPY logs ./logs
COPY docs ./docs

RUN pip install --no-cache-dir -r requirements.txt

CMD ["make", "smoke"]
