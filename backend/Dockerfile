FROM python:3.12-slim

# Muddatlar va o'quv yili Toshkent kuni bo'yicha hisoblanadi
ENV TZ=Asia/Tashkent
WORKDIR /app

COPY requirements.txt requirements-dev.txt constraints.txt ./
RUN pip install --no-cache-dir --upgrade pip==26.3.1 \
    && pip install --no-cache-dir -r requirements-dev.txt -c constraints.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-keep-alive", "75", "--reload"]
