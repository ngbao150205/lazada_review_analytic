"""Load the bundled FastText model once; inference never reads the old registry."""
import threading
from pathlib import Path

from model_constants import MODEL_DIR, MODEL_NAME


class ModelRuntime:
    def __init__(self, model_dir=MODEL_DIR, factory=None):
        self.model_dir = Path(model_dir)
        self.factory = factory
        self.lock = threading.RLock()
        self.model = None

    def current(self):
        with self.lock:
            if self.model is None:
                if self.factory is None:
                    from fasttext_predictor import FastTextPredictor
                    self.factory = FastTextPredictor
                candidate = self.factory(self.model_dir)
                if candidate.model_name != MODEL_NAME:
                    raise ValueError("Predictor does not match the configured FastText model")
                candidate.predict("Sản phẩm tốt")
                self.model = candidate
            return self.model

    def predict(self, text, rating=None):
        return self.current().predict(text, rating=rating)

    def predict_batch(self, reviews):
        model = self.current()
        return {"model_name": model.model_name, "results": model.predict_batch(reviews)}

    def health(self):
        model = self.current()
        return {"status": "healthy", "model_name": model.model_name,
                "checkpoints": model.checkpoints, "activation_error": None}
