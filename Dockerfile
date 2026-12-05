FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
ENV DATA_FILE=/data/data.json
VOLUME /data
CMD ["python", "main.py"]
