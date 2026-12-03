"""Serve the exported multi-branch FastText ensemble using its own artifacts."""

from collections import Counter
import json
import pickle
from pathlib import Path
import re
import unicodedata

import keras
import numpy as np
from underthesea import word_tokenize

from model_constants import MODEL_DIR, MODEL_NAME

VI_KEEP = (
    "0-9a-zA-Záàảãạâấầẩẫậăắằẳẵặéèẻẽẹêếềểễệíìỉĩị"
    "óòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ"
)


def clean_text(text: str) -> str:
    """Match models/DaNhanh_FastText/predict.py, including character inputs."""
    text = unicodedata.normalize("NFC", str(text)).lower()
    text = re.sub(r"(.)\1{2,}", r"\1\1", text)
    text = re.sub(fr"[^{VI_KEEP}\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def merge_negation(tokens, negators):
    merged, index = [], 0
    while index < len(tokens):
        if tokens[index] in negators and index + 1 < len(tokens):
            merged.append(tokens[index] + "_" + tokens[index + 1])
            index += 2
        else:
            merged.append(tokens[index])
            index += 1
    return merged


def _positive_integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"Invalid FastText artifact field: {name}")
    return value


def _vocabulary(value, name):
    if not isinstance(value, dict) or value.get("<PAD>") != 0 or value.get("<OOV>") != 1:
        raise ValueError(f"Invalid FastText vocabulary: {name}")
    if any(not isinstance(key, str) or isinstance(index, bool) or not isinstance(index, int)
           for key, index in value.items()) or set(value.values()) != set(range(len(value))):
        raise ValueError(f"FastText vocabulary IDs must be contiguous: {name}")
    return value


class FastTextPredictor:
    def __init__(self, model_dir: str | Path = MODEL_DIR):
        self.model_dir = Path(model_dir)
        self.model_name = MODEL_NAME
        with (self.model_dir / "meta.json").open(encoding="utf-8") as file:
            metadata = json.load(file)
        self.best_seed = _positive_integer(metadata["best_seed"], "best_seed")
        folds = _positive_integer(metadata["n_folds"], "n_folds")
        if folds != 5:
            raise ValueError("DaNhanh_FastText requires the complete 5-fold ensemble")
        self.checkpoints = [f"seed{self.best_seed}/fold{index}.keras" for index in range(1, folds + 1)]
        for checkpoint in self.checkpoints:
            if not (self.model_dir / checkpoint).is_file():
                raise FileNotFoundError(f"Missing FastText checkpoint: {checkpoint}")

        # This is the trusted training export supplied with the project.
        with (self.model_dir / "artifacts.pkl").open("rb") as file:
            artifacts = pickle.load(file)
        self.word_vocab = _vocabulary(artifacts["vocab"], "vocab")
        self.char_vocab = _vocabulary(artifacts["char_vocab"], "char_vocab")
        self.word_length = _positive_integer(artifacts["MAX_LEN"], "MAX_LEN")
        self.char_length = _positive_integer(artifacts["CHAR_LEN"], "CHAR_LEN")
        self.labels = [str(label) for label in artifacts["classes"]]
        if len(self.labels) != 3 or set(self.labels) != {"Negative", "Neutral", "Positive"}:
            raise ValueError("Invalid FastText label order/classes")
        negators = artifacts["NEGATORS"]
        if not isinstance(negators, (list, tuple, set)) or not all(isinstance(word, str) for word in negators):
            raise ValueError("Invalid FastText NEGATORS artifact")
        self.negators = set(negators)
        self.models = [keras.models.load_model(self.model_dir / name, compile=False) for name in self.checkpoints]
        expected_embeddings = Counter({len(self.word_vocab): 2, len(self.char_vocab): 1})
        for model in self.models:
            embeddings = Counter(layer.input_dim for layer in model.layers if layer.__class__.__name__ == "Embedding")
            if (int(model.get_layer("word_in").output.shape[-1]) != self.word_length
                    or int(model.get_layer("char_in").output.shape[-1]) != self.char_length
                    or int(model.output_shape[-1]) != len(self.labels)
                    or embeddings != expected_embeddings):
                raise ValueError("FastText checkpoint inputs, embeddings or labels do not match artifacts.pkl")

    def _encode(self, tokens, vocabulary, length):
        return keras.utils.pad_sequences(
            [[vocabulary.get(token, 1) for token in tokens]], maxlen=length,
            dtype="int32", padding="post", truncating="post", value=0,
        )

    def preprocess(self, text):
        normalized = clean_text(text)
        if not normalized:
            raise ValueError("Review text is empty after preprocessing")
        words = merge_negation(word_tokenize(normalized, format="text").split(), self.negators)
        return {"word_in": self._encode(words, self.word_vocab, self.word_length),
                "char_in": self._encode(normalized, self.char_vocab, self.char_length)}

    def _predict_inputs(self, inputs, count):
        folds = [np.asarray(model(inputs, training=False)) for model in self.models]
        if any(fold.shape != (count, len(self.labels)) for fold in folds):
            raise RuntimeError("Model returned an invalid batch shape")
        if any(not np.all(np.isfinite(fold)) or np.any(fold < 0) or np.any(fold > 1)
               or not np.allclose(fold.sum(axis=1), 1, atol=1e-4) for fold in folds):
            raise RuntimeError("Model returned invalid probabilities")
        return np.mean(folds, axis=0)

    def _result(self, probabilities):
        index = int(np.argmax(probabilities))
        return {"sentiment": self.labels[index], "confidence": float(probabilities[index])}

    def predict(self, text, rating=None):
        probabilities = self._predict_inputs(self.preprocess(text), 1)[0]
        return {"model_name": self.model_name, **self._result(probabilities)}

    def predict_batch(self, reviews):
        if not 1 <= len(reviews) <= 32:
            raise ValueError("A prediction batch must contain 1 to 32 reviews")
        results, encoded, positions = [None] * len(reviews), [], []
        for index, review in enumerate(reviews):
            try:
                inputs = self.preprocess(review["text"])
            except ValueError as error:
                if str(error) != "Review text is empty after preprocessing":
                    raise
                results[index] = {"review_id": review["review_id"], "error": "unanalyzable_text"}
            else:
                encoded.append(inputs)
                positions.append(index)
        if encoded:
            inputs = {key: np.concatenate([item[key] for item in encoded], axis=0) for key in encoded[0]}
            probabilities = self._predict_inputs(inputs, len(encoded))
            for row, index in enumerate(positions):
                results[index] = {"review_id": reviews[index]["review_id"], **self._result(probabilities[row])}
        return results
