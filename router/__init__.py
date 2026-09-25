from .catalog import load_catalog
from .resolver import Request, resolve
from .runner import run, classify, ProviderError, RETRYABLE, PERMANENT
from .providers import fake_providers


def route(req, catalog=None, providers=None):
    """Resolve then run. Returns (resolution, result)."""
    catalog = catalog or load_catalog()
    resolution = resolve(req, catalog)
    return resolution, run(req, resolution, providers or fake_providers())
