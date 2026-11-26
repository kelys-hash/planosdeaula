FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY dados/habilidades_ei_ao_5ano.json dados/revisar.txt ./dados/
# Os planos ficam em PLANOS_DB: aponte para um disco persistente da hospedagem
ENV PLANOS_DB=/var/data/planos.db
ENV PORT=8000
EXPOSE 8000
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips="*"
