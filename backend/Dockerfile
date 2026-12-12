FROM python:3.12-slim
WORKDIR /app

# Install pinned dependencies first (cached unless requirements.txt changes)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code, preprocessing module (needed to unpickle the bundle) and the model bundle
COPY app.py preprocessing.py ./
COPY models/model_bundle.joblib models/model_bundle.joblib

# Listen on all interfaces inside the container (see HOST in app.py)
ENV HOST=0.0.0.0 PORT=5000
EXPOSE 5000

CMD ["python", "app.py"]
