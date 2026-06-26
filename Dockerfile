FROM python:3.11-alpine
WORKDIR /app
RUN pip install --no-cache-dir flask
COPY blackjack.py .
EXPOSE 5000
CMD ["python", "blackjack.py"]
