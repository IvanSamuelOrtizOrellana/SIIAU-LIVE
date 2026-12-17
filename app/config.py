import json
import os
from pathlib import Path


def load_config() -> dict:
    cfg = json.loads(Path(os.getenv("CONFIG_PATH", "config.json")).read_text(encoding="utf-8"))
    todas = ([{"categoria": "General", **m} for m in cfg["materias"]]
             + [{"categoria": "Optativas", **m} for m in cfg.get("optativas", [])]
             + [{"categoria": "INNI Optativas", **m} for m in cfg.get("optativas_inni", [])])
    inactivas = set(cfg.get("categorias_inactivas", []))
    cfg["materias"] = [m for m in todas if m["categoria"] not in inactivas]
    return cfg
