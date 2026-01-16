"""
DLRM (Deep Learning Recommendation Model) implementation.
"""
import torch
import torch.nn as nn
from typing import List
from telemetry import trace_span


class DLRM(nn.Module):
    """
    Simplified DLRM model for demonstration.

    Architecture:
    - Embedding layers for categorical features
    - MLP (bottom) for continuous features
    - Feature interaction layer
    - MLP (top) for final prediction
    """

    def __init__(
        self,
        num_embeddings_list: List[int],
        embedding_dim: int = 16,
        num_continuous_features: int = 13,
        bottom_mlp_sizes: List[int] = [512, 256, 128],
        top_mlp_sizes: List[int] = [512, 256, 1],
    ):
        super().__init__()

        self.num_embeddings_list = num_embeddings_list
        self.embedding_dim = embedding_dim
        self.num_continuous_features = num_continuous_features

        # Embedding tables for categorical features
        self.embeddings = nn.ModuleList([
            nn.Embedding(num_embeddings, embedding_dim)
            for num_embeddings in num_embeddings_list
        ])

        # Bottom MLP for continuous features
        bottom_layers = []
        input_size = num_continuous_features
        for hidden_size in bottom_mlp_sizes:
            bottom_layers.extend([
                nn.Linear(input_size, hidden_size),
                nn.ReLU(),
            ])
            input_size = hidden_size
        bottom_layers.append(nn.Linear(input_size, embedding_dim))
        self.bottom_mlp = nn.Sequential(*bottom_layers)

        # Top MLP for final prediction
        # Input: concatenated embeddings + bottom MLP output
        num_interactions = (len(num_embeddings_list) + 1) * embedding_dim
        top_layers = []
        input_size = num_interactions
        for hidden_size in top_mlp_sizes[:-1]:
            top_layers.extend([
                nn.Linear(input_size, hidden_size),
                nn.ReLU(),
            ])
            input_size = hidden_size
        top_layers.append(nn.Linear(input_size, top_mlp_sizes[-1]))
        top_layers.append(nn.Sigmoid())
        self.top_mlp = nn.Sequential(*top_layers)

    @trace_span("model_forward")
    def forward(self, continuous_features: torch.Tensor, categorical_features: torch.Tensor):
        """
        Forward pass.

        Args:
            continuous_features: (batch_size, num_continuous_features)
            categorical_features: (batch_size, num_categorical_features)

        Returns:
            predictions: (batch_size, 1)
        """
        # Process continuous features through bottom MLP
        bottom_output = self.bottom_mlp(continuous_features)

        # Process categorical features through embeddings
        embedding_outputs = [
            emb(categorical_features[:, i])
            for i, emb in enumerate(self.embeddings)
        ]

        # Concatenate all embeddings with bottom MLP output
        all_embeddings = torch.cat([bottom_output] + embedding_outputs, dim=1)

        # Final prediction through top MLP
        predictions = self.top_mlp(all_embeddings)

        return predictions


def create_sample_model() -> DLRM:
    """Create a sample DLRM model with default configuration."""
    # Example configuration for a recommendation task
    num_embeddings_list = [1000, 500, 250, 100, 50, 25, 10]  # 7 categorical features
    model = DLRM(
        num_embeddings_list=num_embeddings_list,
        embedding_dim=16,
        num_continuous_features=13,
        bottom_mlp_sizes=[512, 256, 128],
        top_mlp_sizes=[512, 256, 1],
    )

    # Initialize to eval mode
    model.eval()

    return model


def save_sample_model(path: str = "dlrm_model.pt"):
    """Save a sample model to disk."""
    model = create_sample_model()
    torch.save(model.state_dict(), path)
    print(f"Sample model saved to {path}")


def load_model(path: str = "dlrm_model.pt") -> DLRM:
    """Load a trained DLRM model from disk."""
    model = create_sample_model()
    model.load_state_dict(torch.load(path, map_location=torch.device('cpu'), weights_only=True))
    model.eval()
    return model
