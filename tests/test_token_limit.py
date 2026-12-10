from fastembed import TextEmbedding
import numpy as np

model = TextEmbedding(
    model_name="nomic-ai/nomic-embed-text-v1.5-Q",
    threads=2
)

tokenizer = model.model.tokenizer

print("Tokenizer truncation settings:")
print(tokenizer.truncation)

prefix = "search_document: "

for size in [256, 512, 1024]:

    text = prefix + ("insurance " * size)
    encoding = tokenizer.encode(text)

    print(f"\nRequested words: {size}")
    print(f"Encoded tokens: {len(encoding.ids)}")

    vector = next(model.embed([text]))

    assert len(vector) == 768
    assert np.isfinite(vector).all()

    print("Embedding: PASSED")