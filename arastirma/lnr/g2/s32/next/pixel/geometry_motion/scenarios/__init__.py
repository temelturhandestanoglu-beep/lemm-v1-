"""Open analytical tests only."""


def run(path):
    from .sweep import run as scan
    return scan(path)
