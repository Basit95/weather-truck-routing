import logging
import time

import requests

logger = logging.getLogger(__name__)


class ServiceError(Exception):
    """An outside API failed. The message is safe to show to the user."""


def get_json(url, params, service_name, timeout=30):
    """GET a URL and return its JSON. Tries once more if the API is busy."""
    for attempt in (1, 2):
        try:
            response = requests.get(url, params=params, timeout=timeout)
        except requests.RequestException as error:
            logger.warning("%s request failed: %s", service_name, error)
            raise ServiceError(
                f"The {service_name} service did not respond. Please try again."
            ) from error

        busy = response.status_code == 429 or response.status_code >= 500
        if busy and attempt == 1:
            time.sleep(1.5)
            continue
        break

    if response.status_code == 429:
        raise ServiceError(
            f"The {service_name} service is busy right now. Wait a minute and try again."
        )
    if not response.ok:
        logger.warning(
            "%s returned %s: %s", service_name, response.status_code, response.text[:300]
        )
        raise ServiceError(
            f"The {service_name} service could not handle this request. "
            "Check the locations and try again."
        )
    return response.json()