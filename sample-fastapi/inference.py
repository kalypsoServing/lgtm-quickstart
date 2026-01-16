"""
Inference pipeline with preprocessing, inference, and postprocessing.
"""
import logging
from typing import Dict, List, Any

import torch
import numpy as np

from model import DLRM
from telemetry import trace_span


logger = logging.getLogger(__name__)


class InferencePipeline:
    """
    Inference pipeline for DLRM model.
    """

    def __init__(self, model: DLRM):
        self.model = model

    @trace_span("preprocess")
    def preprocess(self, data: List[float]) -> Dict[str, torch.Tensor]:
        """
        Preprocess input data.

        Args:
            data: Raw input data as a list of floats

        Returns:
            Dictionary with preprocessed tensors
        """
        try:
            logger.info("Starting preprocessing", extra={"input_size": len(data)})

            # Expected input format: first 13 values are continuous, rest are categorical
            if len(data) < 20:
                raise ValueError(f"Expected at least 20 features, got {len(data)}")

            # Split into continuous and categorical features
            continuous_features = np.array(data[:13], dtype=np.float32)
            categorical_features = np.array(data[13:20], dtype=np.int64)

            # Normalize continuous features (simple min-max scaling)
            continuous_features = (continuous_features - continuous_features.min()) / (
                continuous_features.max() - continuous_features.min() + 1e-8
            )

            # Convert to tensors
            continuous_tensor = torch.tensor(continuous_features).unsqueeze(0)
            categorical_tensor = torch.tensor(categorical_features).unsqueeze(0)

            # Ensure categorical indices are within bounds
            for i, num_embeddings in enumerate(self.model.num_embeddings_list):
                categorical_tensor[0, i] = categorical_tensor[0, i] % num_embeddings

            result = {
                "continuous": continuous_tensor,
                "categorical": categorical_tensor,
            }

            logger.info(
                "Preprocessing completed",
                extra={
                    "continuous_shape": list(continuous_tensor.shape),
                    "categorical_shape": list(categorical_tensor.shape),
                }
            )

            return result

        except Exception as e:
            logger.error(f"Preprocessing failed: {e}", exc_info=True)
            raise

    @trace_span("inference")
    def inference(self, preprocessed_data: Dict[str, torch.Tensor]) -> torch.Tensor:
        """
        Run model inference.

        Args:
            preprocessed_data: Dictionary with preprocessed tensors

        Returns:
            Model predictions
        """
        try:
            logger.info("Starting inference")

            # Extract tensors
            continuous = preprocessed_data["continuous"]
            categorical = preprocessed_data["categorical"]

            # Run inference
            with torch.no_grad():
                predictions = self.model(continuous, categorical)

            logger.info(
                "Inference completed",
                extra={
                    "output_shape": list(predictions.shape),
                }
            )

            return predictions

        except Exception as e:
            logger.error(f"Inference failed: {e}", exc_info=True)
            raise

    @trace_span("postprocess")
    def postprocess(self, predictions: torch.Tensor) -> Dict[str, Any]:
        """
        Postprocess model predictions.

        Args:
            predictions: Raw model predictions

        Returns:
            Processed prediction results
        """
        try:
            logger.info("Starting postprocessing")

            # Convert to numpy and extract values
            prediction_value = predictions.squeeze().item()

            # Create result dictionary
            result = {
                "prediction": float(prediction_value),
                "confidence": float(prediction_value),  # For binary classification
                "label": "positive" if prediction_value > 0.5 else "negative",
            }

            logger.info(
                "Postprocessing completed",
                extra={
                    "prediction_value": prediction_value,
                    "label": result["label"],
                }
            )

            return result

        except Exception as e:
            logger.error(f"Postprocessing failed: {e}", exc_info=True)
            raise

    @trace_span("predict_pipeline")
    def predict(self, data: List[float]) -> Dict[str, Any]:
        """
        Complete prediction pipeline.

        Args:
            data: Raw input data

        Returns:
            Prediction results
        """
        try:
            logger.info("Starting prediction pipeline")

            # Run pipeline
            preprocessed = self.preprocess(data)
            predictions = self.inference(preprocessed)
            result = self.postprocess(predictions)

            logger.info(
                "Prediction pipeline completed",
                extra={
                    "prediction": result["prediction"],
                }
            )

            return result

        except Exception as e:
            logger.error(f"Prediction pipeline failed: {e}", exc_info=True)
            raise
