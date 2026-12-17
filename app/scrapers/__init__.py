from .mock import MockScraper
from .siiau import SiiauScraper


def crear_scraper(cfg: dict):
    if cfg["fuente"] == "mock":
        return MockScraper()
    if cfg["fuente"] == "siiau":
        return SiiauScraper(cfg["ciclo"], cfg["centro"])
    raise ValueError(f"Fuente desconocida: {cfg['fuente']}")
