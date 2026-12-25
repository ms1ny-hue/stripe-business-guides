FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ask ask
COPY data data
RUN useradd --system app
USER app
ENTRYPOINT ["python", "-m", "ask"]
