FROM python:3.12-slim

# Muddatlar va o'quv yili Toshkent kuni bo'yicha hisoblanadi
ENV TZ=Asia/Tashkent
WORKDIR /app

# PDF hisobot (WeasyPrint): matn joylashuvi uchun Pango va zaxira shrift (asosiy shrift app/reports/fonts ichida)
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-dev.txt constraints.txt ./
RUN pip install --no-cache-dir --upgrade pip==26.3.1 \
    && pip install --no-cache-dir -r requirements-dev.txt -c constraints.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-keep-alive", "75", "--reload"]
