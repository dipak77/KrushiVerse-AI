"""
Edge Model Exporter & Inference Engine for KrushiVision Neural Diagnosis.

Compiles PyTorch vision backbones (MobileNetV3 / ConvNeXt-Nano) into an optimized
standalone TorchScript and ONNX model for lightweight, real neural edge inference
in cloud functions, microservices, and mobile gateways.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import torch
import torch.nn as nn
from PIL import Image
try:
    import torchvision.transforms as transforms
except ImportError:
    transforms = None

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.lake.atomic import atomic_write_json
from core.vision.deep_cnn_branch import DeepCNNBranchV12
from core.vision.hybrid_detector import DISEASE_CLASSES

logger = logging.getLogger("VisionEdgeExporter")

EXPORT_SEED = 42


def _repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


class EdgeCropVisionClassifier(nn.Module):
    """Unified Edge Neural Classifier with Evidential Deep Learning uncertainty head."""

    def __init__(self, backbone_name: str = "mobilenet_v3_small", num_classes: int = len(DISEASE_CLASSES)):
        super().__init__()
        self.backbone = DeepCNNBranchV12(backbone_name=backbone_name, pretrained=False)
        # Clear Grad-CAM autograd hooks for TorchScript / ONNX export compatibility
        for h in getattr(self.backbone, "_hooks", []):
            h.remove()
        self.backbone._hooks = []

        feature_dim = self.backbone.feature_dim
        # Classification head with Softplus activation for Evidential Dirichlet parameters
        self.classifier = nn.Sequential(
            nn.Dropout(p=0.2),
            nn.Linear(feature_dim, 256),
            nn.ReLU(inplace=False),
            nn.Linear(256, num_classes),
            nn.Softplus(),  # Evidence e_k >= 0
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        features, _ = self.backbone(x)
        evidence = self.classifier(features)
        return evidence


class PreprocessedWrapper(nn.Module):
    """Wraps the classifier with ImageNet normalization baked in.

    Exported ONNX/TorchScript artifacts that require callers to remember
    external preprocessing silently produce garbage on raw pixels. This wrapper
    takes 0..1 float input and normalizes internally, so the artifact is
    self-contained: input contract is documented on the model, not tribal.
    """

    def __init__(self, model: EdgeCropVisionClassifier):
        super().__init__()
        self.model = model
        self.register_buffer(
            "mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
        )
        self.register_buffer(
            "std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: float32 in [0, 1], shape (B, 3, H, W)
        x = (x - self.mean) / self.std
        return self.model(x)


def _architecture_hash(model: nn.Module) -> str:
    """Stable fingerprint of the architecture (shapes only, not weights)."""
    import hashlib

    parts = []
    for name, p in model.named_parameters():
        parts.append(f"{name}:{tuple(p.shape)}")
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


def export_edge_models(
    backbone_name: str = "mobilenet_v3_small",
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Exports the EdgeCropVisionClassifier to TorchScript and ONNX."""
    output_dir = output_dir or (ROOT_DIR / "core" / "vision" / "compiled")
    output_dir.mkdir(parents=True, exist_ok=True)

    ts_path = output_dir / f"krushivision_{backbone_name}.pt"
    onnx_path = output_dir / f"krushivision_{backbone_name}.onnx"

    logger.info("Initializing EdgeCropVisionClassifier with backbone %s...", backbone_name)
    torch.manual_seed(EXPORT_SEED)  # reproducible exports
    model = EdgeCropVisionClassifier(backbone_name=backbone_name)
    model.eval()

    dummy_input = torch.randn(1, 3, 224, 224, requires_grad=False)

    # 1. Export TorchScript (Zero external dependencies, fast edge inference)
    logger.info("Tracing TorchScript model to %s...", ts_path)
    t0 = time.time()
    traced_model = torch.jit.trace(model, dummy_input)
    traced_model.save(str(ts_path))
    ts_duration = time.time() - t0
    ts_size_mb = round(ts_path.stat().st_size / (1024 * 1024), 2)
    logger.info("TorchScript export successful! Size: %.2f MB in %.2f s", ts_size_mb, ts_duration)

    # 1b. Export the self-contained preprocessed variant (normalization baked in)
    pre_path = output_dir / f"krushivision_{backbone_name}_preprocessed.pt"
    traced_pre = torch.jit.trace(PreprocessedWrapper(model).eval(), dummy_input)
    traced_pre.save(str(pre_path))

    # 2. Export ONNX if onnx package is present
    onnx_exported = False
    try:
        import onnx
        torch.onnx.export(
            model,
            dummy_input,
            str(onnx_path),
            export_params=True,
            opset_version=14,
            input_names=["input_image"],
            output_names=["evidence_scores"],
        )
        onnx_exported = True
        logger.info("ONNX export successful: %s", onnx_path)
    except Exception as e:
        logger.info("ONNX package not available (%s); TorchScript compiled model ready for edge serving.", e)

    meta = {
        "model_name": f"krushivision_{backbone_name}",
        "backbone": backbone_name,
        "torchscript_path": _repo_relative(ts_path),
        "torchscript_preprocessed_path": _repo_relative(pre_path),
        "torchscript_size_mb": ts_size_mb,
        "onnx_exported": onnx_exported,
        "input_shape": [1, 3, 224, 224],
        "input_contract": "float32 CHW in [0, 1]; preprocessed variant normalizes internally",
        "num_classes": len(DISEASE_CLASSES),
        "disease_classes": [d["id"] for d in DISEASE_CLASSES],
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "export_seed": EXPORT_SEED,
        "architecture_hash": _architecture_hash(model),
        "torch_version": torch.__version__,
        # Honesty: this exporter initializes RANDOM weights. Until a trained
        # checkpoint is wired in, the artifact must never serve farmers.
        "weights": "random_init_not_for_serving",
        "serving_allowed": False,
    }

    meta_file = ROOT_DIR / "core" / "vision" / "MODEL_EDGE_LATEST.json"
    atomic_write_json(meta_file, meta)

    return meta


def infer_edge_diagnosis(
    image_tensor_or_path: Any,
    model_path: Optional[Path] = None,
    *,
    trained_checkpoint: Optional[Path] = None,
    allow_untrained: bool = False,
) -> Dict[str, Any]:
    """Runs real neural edge inference with Evidential Deep Learning uncertainty.

    PROD-GRACE GATE: the exporter initializes RANDOM weights — there is no
    trained checkpoint in this repo. Serving argmax from random weights as a
    "neural diagnosis" would be fabricated. So this function REFUSES by default
    and only runs when the caller explicitly opts into experimental mode
    (allow_untrained=True) or supplies a trained checkpoint path.
    """
    if trained_checkpoint is None and not allow_untrained:
        return {
            "refused": True,
            "reason": "no_trained_checkpoint",
            "detail": (
                "Edge classifier weights are random initialization; no trained "
                "checkpoint is wired in. Refusing to emit a neural diagnosis. "
                "Use the heuristic vision pipeline (needs_more_photos) instead, "
                "or opt into experiments with allow_untrained=True."
            ),
            "is_neural_prediction": False,
            "is_out_of_distribution": True,
            "evidential_uncertainty": 1.0,
            "confidence_pct": 0.0,
            "disease_id": "refused_no_trained_checkpoint",
        }
    if trained_checkpoint is not None:
        model_path = Path(trained_checkpoint)
    else:
        logger.warning(
            "infer_edge_diagnosis running EXPERIMENTAL untrained weights "
            "(allow_untrained=True). Output is not a diagnosis."
        )
    model_path = model_path or (ROOT_DIR / "core" / "vision" / "compiled" / "krushivision_mobilenet_v3_small.pt")
    if not model_path.exists():
        export_edge_models()

    model = torch.jit.load(str(model_path))
    model.eval()

    if isinstance(image_tensor_or_path, (str, Path)):
        try:
            img = Image.open(str(image_tensor_or_path)).convert("RGB")
        except FileNotFoundError:
            raise ValueError(
                f"image file not found: {image_tensor_or_path}"
            )
        except Exception as exc:
            # UnidentifiedImageError subclasses OSError; catch broadly so a
            # non-image path can never fall through to random-tensor inference.
            raise ValueError(
                f"unreadable image input {str(image_tensor_or_path)[:80]!r}: {exc}"
            )
        transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        tensor = transform(img).unsqueeze(0)
    elif isinstance(image_tensor_or_path, torch.Tensor):
        tensor = image_tensor_or_path
        if tensor.dim() == 3:
            tensor = tensor.unsqueeze(0)
        if tensor.dim() != 4 or tensor.shape[1] != 3:
            raise ValueError(
                f"invalid image tensor shape {tuple(tensor.shape)}: expected (B, 3, H, W)"
            )
    elif image_tensor_or_path is None:
        raise ValueError(
            "infer_edge_diagnosis received None: pass an image path or a (B, 3, H, W) tensor"
        )
    else:
        raise ValueError(
            f"invalid input type {type(image_tensor_or_path).__name__}: "
            "pass an image path or a torch tensor (random tensors are refused)"
        )

    with torch.no_grad():
        evidence = model(tensor)  # e_k >= 0, shape (B, K)
        alpha = evidence + 1.0     # Dirichlet alpha_k = e_k + 1
        S = torch.sum(alpha, dim=1, keepdim=True)  # (B, 1)
        prob = alpha / S           # Expected class probability
        K = float(len(DISEASE_CLASSES))
        u = (K / S).squeeze(1)     # per-sample evidential uncertainty in [0, 1]

    def _one(i: int) -> Dict[str, Any]:
        top_idx = int(torch.argmax(prob[i]).item())
        top_class = DISEASE_CLASSES[top_idx]
        return {
            "disease_id": top_class["id"],
            "disease_name_en": top_class["en"],
            "disease_name_mr": top_class["mr"],
            "disease_name_hi": top_class["hi"],
            "crop": top_class["crop"],
            "confidence_pct": round(prob[i, top_idx].item() * 100, 1),
            "evidential_uncertainty": round(float(u[i].item()), 4),
            "is_neural_prediction": True,
            "is_out_of_distribution": bool(u[i].item() > 0.65),
            # Transparent provenance: random-init weights unless a trained
            # checkpoint was supplied. Never treat as a field diagnosis.
            "experimental_untrained_weights": trained_checkpoint is None,
        }

    if tensor.shape[0] == 1:
        return _one(0)
    return [_one(i) for i in range(tensor.shape[0])]


def main():
    parser = argparse.ArgumentParser(description="Export & Test KrushiVision Edge Model")
    parser.add_argument("--export", action="store_true", help="Compile and export edge model")
    parser.add_argument("--test-infer", action="store_true", help="Run real neural inference test")
    args = parser.parse_args()

    meta = export_edge_models()
    print(json.dumps(meta, indent=2))

    if args.test_infer or not args.export:
        print("\nTesting Real Neural Inference on Dummy Leaf Tensor (EXPERIMENTAL opt-in):")
        res = infer_edge_diagnosis(torch.randn(1, 3, 224, 224), allow_untrained=True)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
