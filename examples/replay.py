"""Exercise the real chunker against two synthetic papers using only Python."""
import hashlib
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from docproc import chunk_text


def ingest(papers, manifest, points, fail_after=None):
    pending = {hashlib.sha256(text.encode()).hexdigest(): text for text in papers}
    batch = {key: value for key, value in pending.items() if key not in manifest}
    messages = [chunk for key, text in batch.items() for chunk in chunk_text(key, text)]
    for count, chunk in enumerate(messages, 1):
        # A dictionary models overwrite by key. The service uses its own UUID namespace.
        points[uuid5(NAMESPACE_URL, chunk.chunk_id)] = chunk.text
        if count == fail_after:
            raise InterruptedError("lost acknowledgement")
    manifest.update(batch)
    return len(messages)


if __name__ == "__main__":
    papers = ["A turbine slowed while the inlet pressure stayed constant. " * 4,
              "A second sensor recorded a short temperature spike during startup. " * 4]
    manifest, points = set(), {}
    try:
        ingest(papers, manifest, points, fail_after=1)
    except InterruptedError:
        print("Interrupted:", len(manifest), "committed,", len(points), "visible")
    print("Replay:", ingest(papers, manifest, points), "writes,", len(points), "points")
    print("Next discovery:", ingest(papers, manifest, points), "writes")
