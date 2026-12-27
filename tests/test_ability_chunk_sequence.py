from abilities.chunk_sequence import run


def test_chunks_preserve_order():
    assert run({"items": [1, 2, 3], "size": 2}) == {"chunks": [[1, 2], [3]]}
