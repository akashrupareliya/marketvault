FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .
ENV MARKETVAULT_DATA_DIR=/data
EXPOSE 8765
CMD ["marketvault", "serve", "--host", "0.0.0.0", "--port", "8765"]
