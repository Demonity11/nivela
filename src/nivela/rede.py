"""Conexões HTTPS: no Android o Python não acha os certificados do sistema, então usa os do certifi."""
from __future__ import annotations

import ssl


def contexto_ssl():
    try:
        import certifi
    except ImportError:
        return None
    return ssl.create_default_context(cafile=certifi.where())
