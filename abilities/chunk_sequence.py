"""Generated deterministic ability."""

METADATA = {'name': 'chunk_sequence', 'domain': 'algorithms', 'description': 'Split a sequence into fixed-size chunks without reordering.', 'input_example': {'items': [1, 2, 3], 'size': 2}}

def run(payload: dict) -> dict:
    items = payload.get("items", [])
    size = payload.get("size", 1)
    if not isinstance(items, list):
        raise TypeError("'items' must be a list")
    if not isinstance(size, int) or isinstance(size, bool):
        raise TypeError("'size' must be an integer")
    if size <= 0:
        raise ValueError("'size' must be a positive integer")
    return {"chunks": [items[i:i + size] for i in range(0, len(items), size)]}
