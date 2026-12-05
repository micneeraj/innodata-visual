# Legend Blindness: replay-mode reproduction. No API key is needed or read.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Rebuild every output from the recorded answers (main run and order-swap test), then run the checks.
CMD ["sh", "-c", "python -u run_pipeline.py --replay --cases 60 && python -u run_swap_test.py --replay"]
