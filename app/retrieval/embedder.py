import re
import zlib
from dataclasses import dataclass


@dataclass
class Embedded:
    dense: list[float]
    sparse_indices: list[int]
    sparse_values: list[float]


class BGEM3Embedder:
    """Gerçek model. Ağır olduğu için yalnızca yerelde ve elle çalıştırılan araçlarda kullanılır."""

    dense_dim = 1024

    def __init__(self, batch_size=8, max_length=512):
        from FlagEmbedding import BGEM3FlagModel

        self.model = BGEM3FlagModel("BAAI/bge-m3", use_fp16=False)
        self.batch_size = batch_size
        self.max_length = max_length

    def embed(self, texts):
        out = self.model.encode(
            texts,
            batch_size=self.batch_size,
            max_length=self.max_length,
            return_dense=True,
            return_sparse=True,
        )
        results = []
        for dense, sparse in zip(out["dense_vecs"], out["lexical_weights"]):
            results.append(
                Embedded(
                    dense=[float(x) for x in dense],
                    sparse_indices=[int(token) for token in sparse],
                    sparse_values=[float(weight) for weight in sparse.values()],
                )
            )
        return results


class FakeEmbedder:
    """Test için: model indirmeden, aynı metne hep aynı vektörü veren sahte embedder.

    Kelimeleri sabit bir hash ile 32 kutuya (dense) ve 10000 kutuya (sparse) dağıtır.
    Ortak kelimesi olan metinler benzer çıkar; bu, arama testlerine yeter.
    """

    dense_dim = 32

    def embed(self, texts):
        return [self._one(text) for text in texts]

    def _one(self, text):
        words = re.findall(r"\w+", text.lower())
        dense = [0.0] * self.dense_dim
        sparse = {}
        for word in words:
            h = zlib.crc32(word.encode("utf-8"))
            dense[h % self.dense_dim] += 1.0
            sparse[h % 10000] = sparse.get(h % 10000, 0.0) + 1.0
        if not any(dense):
            dense[0] = 1.0
        return Embedded(dense=dense, sparse_indices=list(sparse), sparse_values=list(sparse.values()))