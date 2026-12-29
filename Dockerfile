FROM python:3.13-slim
WORKDIR /juego
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py respaldar.py ./
COPY juego juego
COPY static static
COPY templates templates
RUN useradd --create-home jugador && mkdir /datos && chown jugador /datos
USER jugador
ENV PARRILLA_DB=/datos/parrilla.db PORT=8000
VOLUME /datos
EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=20s --start-interval=2s CMD python -c "import os,urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/salud', timeout=4)"
# Un proceso con hilos: SQLite y los topes por conexión viven en un solo lugar.
CMD exec gunicorn --workers 1 --threads 8 --bind "0.0.0.0:$PORT" "app:create_app()"
