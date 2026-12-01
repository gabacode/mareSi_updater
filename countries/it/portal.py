import logging
import os
import ssl
from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx

from .config import AB_LAYER, CERT_PATH, HEADERS, LAYERS, PORTALE_URL


class RequestError(Exception):

    def __init__(self, url, status_code, code):
        self.url = url
        self.status_code = status_code
        self.code = code
        super().__init__(f"HTTP {status_code} for area {code}: {url}")


class Portal:
    def __init__(self):
        if not os.path.exists(CERT_PATH):
            raise FileNotFoundError(f"Certificate not found at {CERT_PATH}. Please provide a valid certificate.")
        context = httpx.create_ssl_context(verify=CERT_PATH)
        context.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
        self.client = httpx.Client(verify=context, headers=HEADERS, timeout=60.0)

    @staticmethod
    def area_url(code):
        return f"{PORTALE_URL}/datiArea?codiceArea={code}&tipoArea=AB&isFuoriNorma=undefined"

    def layer(self, istat):
        """Download Features for a given ISTAT code."""
        response = self.client.get(f"{PORTALE_URL}/{AB_LAYER}/{istat}")
        response.raise_for_status()
        features = response.json().get("features")
        if not features:
            raise ValueError(f"No features found for {istat}")
        return features

    def layers(self):
        """Download features for all regions."""
        layers, failed = {}, []
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {executor.submit(self.layer, istat): name for name, (istat, _) in LAYERS.items()}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    layers[name] = future.result()
                except Exception as error:
                    failed.append(name)
                    logging.warning(f"Layer {name} not downloaded: {error}")
        return layers, failed

    def area(self, code):
        url = self.area_url(code)
        response = self.client.get(url)
        if response.status_code != 200:
            raise RequestError(url, response.status_code, code)
        return response.json()

    def close(self):
        self.client.close()
