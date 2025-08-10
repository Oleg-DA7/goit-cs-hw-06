# Використання базового образу Python
FROM python:3.10-slim

# Встановлення робочої директорії
WORKDIR /app

# Копіювання файлу з залежностями та їх встановлення
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копіювання решти файлів проєкту
COPY . .

# Відкриття порту 5000 (UDP)
EXPOSE 5000/udp

# Команда для запуску Socket-сервера
CMD ["python", "main.py"]