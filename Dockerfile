FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

WORKDIR /app

# پیش‌نیازهای WeasyPrint برای رندر دقیق PDF فارسی
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libpangoft2-1.0-0 \
    libharfbuzz0b \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# دانلود خودکار فونت وزیرمتن داخل کانتینر (نیازی به دانلود دستی نیست)
RUN mkdir -p /app/app/templates/fonts \
    && curl -sSL "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/ttf/Vazirmatn-Regular.ttf" \
       -o /app/app/templates/fonts/Vazirmatn-Regular.ttf \
    && curl -sSL "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/ttf/Vazirmatn-Bold.ttf" \
       -o /app/app/templates/fonts/Vazirmatn-Bold.ttf

EXPOSE 7860

CMD ["python", "-m", "app.main"]