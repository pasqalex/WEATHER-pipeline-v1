import os
import requests
import logging
import json
import yaml
import time
import functools


from dotenv import load_dotenv
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from datetime import datetime, timezone

from logging_config import configure_logging

load_dotenv()
configure_logging()
logger = logging.getLogger(__name__)


def timeit_decorator(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        logger.info(f"START {function.__name__}:")

        start_time = time.perf_counter()

        result = function(*args, **kwargs)

        logger.info(f'Function [{function.__name__}] completed successfully in {time.perf_counter() - start_time:.4f} seconds')
        return result
    return wrapper


def retry(max_attemps=5, delay=1):
    def decorator(function):
        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            for attemp in range(1, max_attemps + 1):
                try:
                    return function(*args, **kwargs)
                except Exception as e:
                    if attemp == max_attemps:
                        raise e
                    time.sleep(delay)
        return wrapper
    return decorator

@timeit_decorator
def fetch_data(
        config_source: dict
    ) -> str:
    url = config_source['url']
    parameters = {**config_source['parameters']}
    timeout = config_source['timeout']

    logger.debug("With parameters: %s, %s", parameters, timeout)

    logger.info("Making a request to a URL: %s", url)

    with requests.Session() as session:
        retryStrategy = Retry(
            total=10,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )

        session.mount("https://", HTTPAdapter(max_retries=retryStrategy))
        session.mount("http://", HTTPAdapter(max_retries=retryStrategy))

        response = session.get(
            url,
            params=parameters,
            timeout=timeout
        )
        response.raise_for_status()

        if not response.content:
            raise ValueError("API return EMPTY file")

        raw_data = response.text

        logger.info("API return OK file")
    return raw_data


def parse_data(
        raw_data: str
    ) -> dict:
    try:
        json_data = json.loads(raw_data)
        logger.info("JSON parsed SUCCESSFULLY")
    except json.JSONDecodeError as e:
        logger.error("Raw response: %s", raw_data[:500])
        raise ValueError("API didn't return JSON") from e
    return json_data


def save_data(
        json_data, file_path: str
    ) -> None:
    with open(file_path, 'w', encoding='UTF-8') as file:
        json.dump(json_data, file, ensure_ascii=False)

    logger.info("Data saved to %s", file_path)


if __name__ == "__main__":

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    PROJECT_ROOT = os.path.dirname(BASE_DIR)
    config_path = os.path.join(PROJECT_ROOT, "config", "source.yml")
    raw_dir = os.path.join(PROJECT_ROOT, "data", "raw")
    os.makedirs(raw_dir, exist_ok=True)
    try:
        with open(config_path, "r", encoding="utf-8") as file:
            sources = yaml.safe_load(file)
            if not sources:
                raise ValueError(f"Config file at {config_path} is EMPTY")
    except FileNotFoundError:
        logger.error("Config file not found at %s", config_path)
        exit(1)

    success_count = 0
    failed_sources = []
    

    for source_name, config in sources.items(): 
        try:
            file_path = os.path.join(raw_dir, f"{source_name}-{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H-%M')}.json")
            
            token = None

            if config.get("token_env"):
                token = os.getenv(config.get("token_env"))
                if not token:
                    raise ValueError("Token NOT FOUND in .env")
                config["parameters"]["appid"] = token

            if token:
                config["parameters"]["appid"] = token

            raw_data = fetch_data(config)
            json_data = parse_data(raw_data)
            save_data(json_data, file_path)
            # loadToDB(file_path)
            success_count += 1
            logger.info("API [ %s ] -- done", source_name)
        except Exception as e:
            logger.error("API [ %s ] -- failed with error: %s", source_name, e)
            failed_sources.append(source_name)

    
    logger.info(f"Result: SUCCESS - {success_count}; FAILED - {len(failed_sources)};")
    if failed_sources:
        logger.warning("Failed API: [ %s ]", failed_sources)