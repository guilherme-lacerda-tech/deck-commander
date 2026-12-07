from __future__ import annotations

import json
import re
import time
import urllib.request
from urllib.request import urlopen


def extrair_codigo(texto: str) -> str:
    texto = re.sub(r"", "", texto, flags=re.S)
    m = re.search(r"
