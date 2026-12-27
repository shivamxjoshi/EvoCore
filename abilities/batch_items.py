"""Generated deterministic ability."""

METADATA = {'name': 'batch_items', 'domain': 'automation', 'description': 'Split a list into deterministic batches of a requested size.', 'input_example': {'items': [1, 2, 3], 'size': 2, 'include_count': True}}

def run(payload: dict) -> dict:
    items = payload.get("items", [])
    size = payload.get("size", 1)
    if not isinstance(items, list):
        raise TypeError("'items' must be a list")
    if not isinstance(size, int) or isinstance(size, bool):
        raise TypeError("'size' must be an integer")
    if size <= 0:
        raise ValueError("'size' must be a positive integer")
    result = {"batches": [items[i:i + size] for i in range(0, len(items), size)]}
    if payload.get("include_count", False):
        result["item_count"] = len(items)
    return result
