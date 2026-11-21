from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_config(path=None):
    cfg = yaml.safe_load(Path(path or ROOT / "config.yaml").read_text())
    persist = Path(cfg["vector_store"]["persist_dir"])
    if not persist.is_absolute():
        persist = ROOT / persist
    cfg["vector_store"]["persist_dir"] = str(persist)
    return cfg
