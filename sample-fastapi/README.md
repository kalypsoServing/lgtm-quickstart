# FastAPI DLRM Prediction Service

FastAPI application with PyTorch DLRM (Deep Learning Recommendation Model).

## Features

- **PyTorch DLRM Model**: Deep Learning Recommendation Model implementation
- **FastAPI**: Modern, fast web framework with automatic API documentation
- **Production Ready**: Designed for OpenTelemetry auto-instrumentation via operator

## Architecture

```
Input → Preprocessing → Inference → Postprocessing → Output
```

### Components

1. **Model (`model.py`)**: PyTorch DLRM implementation
   - Embedding layers for categorical features
   - MLP for continuous features
   - Feature interaction
   - Top MLP for predictions

2. **Inference Pipeline (`inference.py`)**: Prediction pipeline
   - `preprocess()`: Data normalization and feature extraction
   - `inference()`: Model forward pass
   - `postprocess()`: Result formatting

3. **API (`main.py`)**: FastAPI application
   - `/predict`: Prediction endpoint
   - `/health`: Health check
   - `/`: Service info

## Installation

### Prerequisites

- Python 3.14+
- uv (recommended) or pip
- Podman

### Setup

```bash
# Clone the repository
cd sample-fastapi

# Install dependencies with uv
uv sync

# Or with pip
pip install -e .

# Copy environment configuration
cp .env.example .env
```

## Configuration

Environment variables (see `.env.example`):

- `MODEL_PATH`: Path to the model file (default: `dlrm_model.pt`)
- `HOST`: Server host (default: `0.0.0.0`)
- `PORT`: Server port (default: `8080`)
- `LOG_LEVEL`: Logging level (default: `info`)

## Usage

### Start the Server

```bash
# Using uv
uv run python main.py

# Or directly
python main.py
```

The server will start at `http://localhost:8080`.

### API Documentation

- Swagger UI: http://localhost:8080/docs
- ReDoc: http://localhost:8080/redoc

### Make Predictions

```bash
# Health check
curl http://localhost:8080/health

# Make a prediction
curl -X POST http://localhost:8080/predict \
  -H "Content-Type: application/json" \
  -d '{
    "data": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 1, 2, 3, 4, 5, 6, 7]
  }'
```

**Input Format:**
- First 13 values: Continuous features (floats)
- Next 7 values: Categorical features (integers)

**Response:**
```json
{
  "prediction": 0.542,
  "confidence": 0.542,
  "label": "positive"
}
```

## OpenTelemetry Integration

This application is designed to work with **OpenTelemetry Operator auto-instrumentation**. The operator will automatically inject observability capabilities into the application at runtime.

### Auto-Instrumentation via OpenTelemetry Operator

When deployed to Kubernetes with the OpenTelemetry Operator, add the auto-instrumentation annotation to your pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  annotations:
    instrumentation.opentelemetry.io/inject-python: "true"
spec:
  containers:
  - name: sample-fastapi
    image: sample-fastapi:latest
```

The operator will automatically:
- Inject OpenTelemetry SDK
- Configure traces and metrics exporters
- Instrument FastAPI automatically
- Add distributed tracing headers

### Benefits of Auto-Instrumentation

- **No code changes required**: Application code remains clean
- **Centralized configuration**: Manage observability settings via operator
- **Automatic updates**: Operator handles SDK version updates
- **Consistent instrumentation**: Same approach across all services

## Development

### Project Structure

```
sample-fastapi/
├── main.py              # FastAPI application
├── model.py             # DLRM model implementation
├── inference.py         # Inference pipeline
├── pyproject.toml       # Dependencies
├── .env.example         # Environment configuration template
└── README.md            # This file
```

### Running Tests

```bash
# Install development dependencies
uv add --dev pytest pytest-asyncio httpx

# Run tests (to be implemented)
pytest
```

### Model Training

The application creates a sample model on first run. To use a custom trained model:

1. Train your DLRM model
2. Save the model state dict: `torch.save(model.state_dict(), "dlrm_model.pt")`
3. Update `MODEL_PATH` in `.env`

## Podman

```dockerfile
FROM python:3.14-slim

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen

COPY . .

EXPOSE 8080

CMD ["python", "main.py"]
```

Build and run:
```bash
podman build -t sample-fastapi .
podman run -p 8080:8080 sample-fastapi
```

## Kubernetes Deployment with OpenTelemetry

Example deployment with auto-instrumentation:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sample-fastapi
spec:
  replicas: 3
  selector:
    matchLabels:
      app: sample-fastapi
  template:
    metadata:
      labels:
        app: sample-fastapi
      annotations:
        instrumentation.opentelemetry.io/inject-python: "true"
    spec:
      containers:
      - name: sample-fastapi
        image: sample-fastapi:latest
        ports:
        - containerPort: 8080
        env:
        - name: MODEL_PATH
          value: "/models/dlrm_model.pt"
```

## Pyroscope 프로파일링 설정

### Podman 이미지 빌드

```bash
# 이미지 빌드
podman build -t sample-fastapi:latest .

# Kind 클러스터에 이미지 로드 (archive 방식)
podman save -o sample-fastapi.tar sample-fastapi:latest
kind load image-archive sample-fastapi.tar --name kind
rm sample-fastapi.tar
```

### Kubernetes 배포

```bash
# Deployment 생성 (Pyroscope annotation 포함)
kubectl apply -k k8s/base

# Pod 상태 확인
kubectl get pods -l app=sample-fastapi

# 로그 확인
kubectl logs -f deployment/sample-fastapi
```

### Pyroscope 프로파일링 확인

1. **Grafana에서 확인:**
   ```bash
   kubectl port-forward -n grafana svc/grafana 3000:80
   # http://localhost:3000 접속
   # Explore → Pyroscope data source 선택
   # Service: sample-fastapi 검색
   ```

2. **Pyroscope UI에서 확인:**
   ```bash
   kubectl port-forward -n pyroscope svc/pyroscope 4040:4040
   # http://localhost:4040 접속
   ```

### Deployment 설정 설명

`deployment.yaml` 파일에는 다음 Pyroscope annotation이 포함되어 있습니다:

```yaml
annotations:
  profiles.grafana.com/cpu.scrape: "true"
  profiles.grafana.com/cpu.port: "8080"
  profiles.grafana.com/memory.scrape: "true"
  profiles.grafana.com/memory.port: "8080"
```

이 annotation들은 Grafana Alloy가 자동으로 프로파일을 수집하도록 설정합니다.

### Python에서 Pyroscope SDK 사용 (선택)

더 상세한 프로파일링을 위해 Pyroscope Python SDK를 사용할 수 있습니다:

```python
# pyproject.toml에 추가
dependencies = [
    "fastapi",
    "uvicorn",
    "torch",
    "pyroscope-io>=0.8.7",  # 추가
]
```

```python
# main.py에 추가
import pyroscope

pyroscope.configure(
    application_name="sample-fastapi",
    server_address="http://pyroscope.pyroscope.svc.cluster.local:4040",
    tags={
        "env": "production",
        "region": "us-west",
    }
)

# FastAPI 앱 실행
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
```

## License

MIT