import numpy as np

from eval.compare_search import bm25_scores, fuse


def test_bm25_prefers_rare_shared_words():
    texts = ["Die Bank führt ein Inventar", "Die Bank meldet einen Vorfall", "Die Bank prüft"]
    assert np.argmax(bm25_scores("Welches Inventar führt die Bank?", texts)) == 0
    assert not bm25_scores("Leitzins", texts).any()


def test_fuse_rewards_agreement():
    assert fuse([1, 2, 3], [2, 3, 1])[0] == 2
    assert sorted(fuse([1, 2, 3], [2, 3, 1])) == [1, 2, 3]
