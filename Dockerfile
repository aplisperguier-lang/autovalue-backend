# Usa imagen con Chrome preinstalado
FROM selenium/standalone-chrome:latest

USER root

# Instalar Python
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Directorio de trabajo
WORKDIR /app

# Copiar requirements
COPY requirements.txt .

# Instalar dependencias Python
RUN pip3 install --no-cache-dir -r requirements.txt

# Copiar código
COPY . .

# Puerto
EXPOSE 5000

# Variable de entorno para Chrome
ENV CHROME_BIN=/usr/bin/google-chrome

# Comando de inicio
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--timeout", "120", "app:app"]
