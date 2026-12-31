"""Downloads the local search model, always the same version, into Hugging Face's folder
(HF_HOME). Used by the Dockerfile, so that the hosted server never downloads anything."""
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from app.config import EMBEDDING_MODEL

# The version that data/eval was scored with.
REVISION = "4328cf26390c98c5e3c738b4460a05b95f4911f5"
FILES = ["*.json", "1_Pooling/*", "model.safetensors", "sentencepiece.bpe.model"]


def main() -> None:
    folder = Path(snapshot_download(EMBEDDING_MODEL, revision=REVISION, allow_patterns=FILES))
    # The server asks for the model by name only, which offline means this version.
    ref = folder.parents[1] / "refs" / "main"
    ref.parent.mkdir(exist_ok=True)
    ref.write_text(REVISION)
    print(EMBEDDING_MODEL, REVISION)


if __name__ == "__main__":
    main()
