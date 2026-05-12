# Используем официальный легкий образ Python
FROM python:3.10-slim

# Устанавливаем системные зависимости (ffmpeg и curl)
RUN apt-get update && \
    apt-get install -y ffmpeg && \
    rm -rf /var/lib/apt/lists/*

# Устанавливаем рабочую директорию внутри контейнера
WORKDIR /app

# Копируем файл зависимостей
COPY requirements.txt .

# Устанавливаем Python-зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь код проекта (app.py и папку templates) в контейнер
COPY . .

# Создаем папку для загрузок внутри контейнера
RUN mkdir -p downloads

# Открываем порт 5000
EXPOSE 5000

# Запускаем приложение через Gunicorn
# -w 4: 4 рабочих процесса
# --threads 2: 2 потока на процесс
# -b 0.0.0.0:5000: принимать соединения на всех интерфейсах
CMD ["gunicorn", "-w", "4", "--threads", "2", "--timeout", "300", "-b", "0.0.0.0:5000", "app:app"]