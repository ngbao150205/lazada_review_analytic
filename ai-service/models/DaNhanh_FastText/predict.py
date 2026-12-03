# Dùng lại mô hình đa nhánh + FastText. Cần: tensorflow, underthesea, numpy
import os, re, glob, pickle, json, unicodedata
import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing.sequence import pad_sequences
from underthesea import word_tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
meta = json.load(open(os.path.join(HERE, "meta.json"), encoding="utf-8"))
art = pickle.load(open(os.path.join(HERE, "artifacts.pkl"), "rb"))
vocab, char_vocab, classes = art["vocab"], art["char_vocab"], art["classes"]
MAX_LEN, CHAR_LEN, NEGATORS = art["MAX_LEN"], art["CHAR_LEN"], set(art["NEGATORS"])
models = [tf.keras.models.load_model(p, compile=False)
          for p in sorted(glob.glob(os.path.join(HERE, f"seed{meta['best_seed']}", "fold*.keras")))]

_vi_keep = (r"0-9a-zA-Z" r"áàảãạâấầẩẫậăắằẳẵặ" r"éèẻẽẹêếềểễệ" r"íìỉĩị"
            r"óòỏõọôốồổỗộơớờởỡợ" r"úùủũụưứừửữự" r"ýỳỷỹỵ" r"đ")

def clean_text(text):
    text = unicodedata.normalize("NFC", str(text)).lower()
    text = re.sub(r"(.)\1{2,}", r"\1\1", text)
    text = re.sub(fr"[^{_vi_keep}\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def merge_negation(tokens):
    out, i = [], 0
    while i < len(tokens):
        if tokens[i] in NEGATORS and i + 1 < len(tokens):
            out.append(tokens[i] + "_" + tokens[i + 1]); i += 2
        else:
            out.append(tokens[i]); i += 1
    return out

def uts_tokenize(text):
    clean = clean_text(text)
    return " ".join(merge_negation(word_tokenize(clean, format="text").split())) if clean else ""

def predict(texts):
    if isinstance(texts, str): texts = [texts]
    uts = [uts_tokenize(t) for t in texts]; cl = [clean_text(t) for t in texts]
    xw = pad_sequences([[vocab.get(t, 1) for t in s.split()] for s in uts], maxlen=MAX_LEN, padding="post", truncating="post")
    xc = pad_sequences([[char_vocab.get(c, 1) for c in s] for s in cl], maxlen=CHAR_LEN, padding="post", truncating="post")
    P = np.mean([m.predict([xw, xc], verbose=0) for m in models], axis=0)
    return [{"label": classes[i], "probs": {c: round(float(p), 4) for c, p in zip(classes, row)}}
            for i, row in zip(P.argmax(1), P)]

if __name__ == "__main__":
    for t in ["Sản phẩm rất tốt, giao hàng nhanh, đóng gói cẩn thận", "hàng kém chất lượng, không đáng tiền", "bình thường, tạm được"]:
        print(t, "->", predict(t)[0])
