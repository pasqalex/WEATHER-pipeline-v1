import sys
import os
import pandas as pd
import logging
import json
import pathlib

from dotenv import load_dotenv
from datetime import datetime
from logging_config import configure_logging
from decorators import timeit_decorator, retry, handle_error

load_dotenv()
configure_logging()

BASE_DIR = pathlib.Path(__file__).resolve()
PROJECT_DIR = BASE_DIR.parents[1]
JSON_DIR = PROJECT_DIR / 'data' / 'raw'


def transform_weather(file_path: str) -> DataFrame:
    with open(file_path, 'r', encoding='utf-8') as f_i:
        batch = json.load(f_i)
    
    rows = []
    if 'openweather' in batch:
        openweather = batch['openweather']
        rows.append({
            'source': 'openweather',
            'city': openweather.get('name'),
            'timestamp': pd.to_datetime(openweather.get('dt'), unit='s'),
            'temperature': openweather.get('main', {}).get('temp'),
            'humidity': openweather.get('main', {}).get('humidity'),
            'wind_speed': openweather.get('wind', {}).get('speed'),
            'wind_gust': openweather.get('wind', {}).get('gust')
        })

    openmeteo = batch.get('openmeteo')
    if openmeteo:
        current = openmeteo.get('current', {})
        dt_openmeteo = pd.to_datetime(current.get('time'))

        rows.append({
            'source': 'openmeteo',
            'city': 'Otofuke',
            'timestamp': dt_openmeteo,
            'temperature': current.get('temperature_2m'),
            'humidity': current.get('relative_humidity_2m'),
            'wind_speed': current.get('wind_speed_10m'),
            'wind_gust': current.get('wind_gusts_10m'),
        })

    df = pd.DataFrame(rows)
    return df

if __name__ == '__main__':
    for file in JSON_DIR.iterdir():
        if file.suffix == '.json':
            print(transform_weather(str(file)))