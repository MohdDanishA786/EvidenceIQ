"""Line-based document comparison with references to original evidence."""
from difflib import SequenceMatcher


def compare_documents(left, right):
    a, b = list(left), list(right)
    matcher = SequenceMatcher(None, [x["text"] for x in a], [x["text"] for x in b], autojunk=False)
    return [{"change": tag, "left": a[i:j], "right": b[k:l]}
            for tag, i, j, k, l in matcher.get_opcodes() if tag != "equal"]
