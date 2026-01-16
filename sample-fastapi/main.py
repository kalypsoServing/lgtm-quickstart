"""
FastAPI application with PyTorch DLRM.
"""
import os
import logging
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from opentelemetry import trace

from model import load_model, save_sample_model, create_sample_model
from inference import InferencePipeline
from telemetry import setup_telemetry, trace_span


# Configuration
MODEL_PATH = os.getenv("MODEL_PATH", "dlrm_model.pt")

# Global variables
pipeline: InferencePipeline = None
logger = logging.getLogger(__name__)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class PredictionRequest(BaseModel):
    """Request model for /predict endpoint."""
    data: List[float] = Field(
        ...,
        description="Input features (first 13 are continuous, next 7 are categorical)",
        min_length=20,
        examples=[[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 1, 2, 3, 4, 5, 6, 7]]
    )


class PredictionResponse(BaseModel):
    """Response model for /predict endpoint."""
    prediction: float = Field(..., description="Prediction score (0-1)")
    confidence: float = Field(..., description="Confidence score")
    label: str = Field(..., description="Predicted label")


@trace_span("load_model")
def load_or_create_model():
    """Load existing model or create a new sample model."""
    if os.path.exists(MODEL_PATH):
        logger.info(f"Loading model from {MODEL_PATH}")
        model = load_model(MODEL_PATH)
    else:
        logger.warning(f"Model file not found at {MODEL_PATH}, creating sample model")
        model = create_sample_model()
        save_sample_model(MODEL_PATH)
        logger.info(f"Sample model saved to {MODEL_PATH}")
    return model


@trace_span("init_pipeline")
def initialize_pipeline(model):
    """Initialize the inference pipeline."""
    global pipeline
    pipeline = InferencePipeline(model)
    logger.info("Inference pipeline initialized")


@trace_span("app_startup")
def startup():
    """Application startup logic."""
    logger.info("Starting application...")
    model = load_or_create_model()
    initialize_pipeline(model)


@trace_span("app_shutdown")
def shutdown():
    """Application shutdown logic."""
    logger.info("Shutting down application...")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Setup Telemetry (OTel + Pyroscope)
    setup_telemetry()

    # Startup
    startup()

    yield

    # Shutdown
    shutdown()


# Create FastAPI app
app = FastAPI(
    title="DLRM Prediction Service",
    description="FastAPI service with PyTorch DLRM model",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "DLRM Prediction Service",
        "version": "0.1.0",
        "status": "healthy",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "model_loaded": pipeline is not None,
    }


@trace_span("run_inference")
def run_inference(data: List[float]):
    """Run inference on the input data."""
    result = pipeline.predict(data)
    return result


@trace_span("predict_endpoint")
def predict_logic(request: PredictionRequest):
    """Core prediction logic with tracing."""
    span = trace.get_current_span()

    if pipeline is None:
        span.set_attribute("error", True)
        span.add_event("Model not loaded")
        raise HTTPException(status_code=503, detail="Model not loaded")

    # Add input metadata to span
    span.set_attribute("input.length", len(request.data))

    # Run prediction pipeline
    result = run_inference(request.data)

    # Add output metadata to span
    span.set_attribute("prediction.score", result.get("prediction", 0.0))
    span.set_attribute("prediction.label", result.get("label", ""))

    return PredictionResponse(**result)


@app.post("/predict", response_model=PredictionResponse)
async def predict(request: PredictionRequest):
    """
    Prediction endpoint.

    Accepts input data and returns predictions from the DLRM model.
    """
    try:
        return predict_logic(request)
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


def main():
    """Run the application."""
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
        log_level="info",
    )


if __name__ == "__main__":
    main()
