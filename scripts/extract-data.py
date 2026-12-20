import requests
import logging
import json
import os
import yaml
import functools
import sys
import pathlib


from dotenv import load_dotenv
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from datetime import datetime, timezone
from typing import Any

from logging_config import configure_logging
from decorators import timeit_decorator, retry, handle_error

load_dotenv()
configure_logging()
logger = logging.getLogger(__name__)

BASE_DIR = pathlib.Path(__file__).resolve()
PROJECT_ROOT = BASE_DIR.parents[1]
CONFIG_PATH = PROJECT_ROOT.joinpath('config', 'source.yml')
RAW_DIR = PROJECT_ROOT.joinpath('data', 'raw')


def read_config() -> dict:

    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f'Config gile not found at {CONFIG_PATH}')

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as file:
            sources = yaml.safe_load(file)
            if not sources:
                raise ValueError(f"Config file at {CONFIG_PATH} is EMPTY")
    except (FileNotFoundError, ValueError):
        logger.error("Config file not found at %s", CONFIG_PATH)
        sys.exit(1)
    return sources

@timeit_decorator
@handle_error
def fetch_data(
        url: str,
        parameters: dict,
        timeout: int) -> str:

    logger.info("Making a request to a URL: %s", url)

    with requests.Session() as session:
        retry_strategy = Retry(
            total=10,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )

        session.mount("https://", HTTPAdapter(max_retries=retry_strategy))
        session.mount("http://", HTTPAdapter(max_retries=retry_strategy))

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

@handle_error
def parse_data(
        raw_data: str) -> Any:
    try:
        json_data = json.loads(raw_data)
        logger.info("JSON parsed SUCCESSFULLY")
    except json.JSONDecodeError as e:
        logger.error("Raw response: %s", raw_data[:500])
        raise ValueError("API didn't return JSON") from e
    return json_data

def data_dump(
        storage: dict,
        source_name: str,
        json_data: dict) -> None:

    storage[source_name] = json_data
    logger.debug('Data for [ %s ] collected in memory', source_name)

@handle_error
def save_batch(
        storage: dict,
        file_path: str) -> None:
    with open(file_path, 'w', encoding='UTF-8') as file:
        json.dump(storage, file, ensure_ascii=False, indent=2)

    logger.info("Batch saved to %s", file_path)

if __name__ == "__main__":

    logger.info('\nExtraction starts here:')

    try:
        sources = read_config()
    except Exception as e:
        logger.critical(f'Failed to load config: {e}')
        sys.exit(1)

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    save_time_dt = datetime.now(timezone.utc)
    save_time_dt_str = save_time_dt.strftime('%Y_%m-%d_%H_%M')
    all_raw_data = {'_meta': {'run_time': save_time_dt.isoformat()}}

    success_count = 0
    failed_sources = []

    for source_name, config in sources.items():
        try:
            parameters = config.get('parameters', {}).copy()
            auth = config.get('auth', {}).copy()
            url = config['url']
            timeout = config.get('options', {}).get('timeout') or 5

            token = None

            if auth:
                token_name = auth['token_env']
                token = os.getenv(token_name)
                if not token:
                    raise ValueError(f'Token {token_name} NOT FOUND in .env')
                parameters['appid'] = token

            raw_data = fetch_data(url, parameters, timeout)
            json_data = parse_data(raw_data)
            data_dump(all_raw_data, source_name, json_data)

            success_count += 1
            logger.info("API [ %s ] -- done", source_name)
        except Exception as e:
            logger.error("API [ %s ] -- failed with error: %s", source_name, e)
            failed_sources.append(source_name)
    if all_raw_data:
        file_path = RAW_DIR / f'raw_batch_{save_time_dt_str}.json'
        save_batch(all_raw_data, str(file_path))

    
    logger.info("Result: SUCCESS - %s; FAILED - %s;", success_count, len(failed_sources))
    if failed_sources:
        logger.warning("Failed API: [ %s ]", failed_sources)
        sys.exit(1)