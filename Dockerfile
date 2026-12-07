FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY static ./static
ENV PYTHONUNBUFFERED=1
EXPOSE 8765
ENV PORT=8765
CMD ["python", "server.py", "--no-browser"]
