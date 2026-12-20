import pandas as pd
import logging
import json
import pathlib

from datetime import datetime, timezone
from logging_config import configure_logging
from decorators import timeit_decorator, retry, handle_error

configure_logging()

BASE_DIR = pathlib.Path(__file__).resolve()
PROJECT_DIR = BASE_DIR.parents[1]
JSON_DIR = PROJECT_DIR / 'data' / 'raw'

logger = logging.getLogger(__name__)

def transform_weather(file_path: str) -> DataFrame:
    with open(file_path, 'r', encoding='utf-8') as f_o:
        batch = json.load(f_o)
    
    rows = []

    run_time = batch.get('_meta', {}).get('run_time')

    if not run_time:
        logger.warning("Batch didn't have _meta.run_time!")
        run_time = pd.NaT

    if 'openweather' in batch:
        open_weather = batch['openweather']

        main = open_weather.get('main', {})
        wind = open_weather.get('wind', {})
        sys = open_weather.get('sys', {})
        weather = open_weather.get('weather', {})

        coord = open_weather.get('coord', {})

        rows.append({
            'source': 'openweather',
        
            'description': weather[0].get('main'),
            'timestamp': pd.to_datetime(run_time, utc=True),
            # MAIN block:
            'temperature': main.get('temp'),
            'humidity': main.get('humidity'),
            'pressure': main.get('pressure'),
            # WIND block:
            'wind_speed': wind.get('speed'),
            'gust': wind.get('gust'),
            # SYS block:
            'country': sys.get('country'),
            'sunrise': pd.to_datetime(sys.get('sunrise'), unit='s', utc=True),
            'sunset': pd.to_datetime(sys.get('sunset'), unit='s', utc=True)
        })


    if 'openmeteo' in batch:
        open_meteo = batch['openmeteo']

        current = open_meteo.get('current', {})
        daily = open_meteo.get('daily', {})
        sunrise_om = pd.to_datetime(daily.get('sunrise')[0]).tz_localize(open_meteo.get('timezone')).tz_convert('UTC')
        sunset_om = pd.to_datetime(daily.get('sunset')[0]).tz_localize(open_meteo.get('timezone')).tz_convert('UTC')

        country_om = None

        if round(coord.get('lon'), 0) == round(open_meteo.get('longitude'), 0) and round(coord.get('lat'), 0) == round(open_meteo.get('latitude'), 0):
            country_om = sys.get('country')

        rows.append({
            'source': 'openmeteo',
            
            'country': country_om,
            'timestamp': pd.to_datetime(run_time, utc=True), #pd.to_datetime(current.get('time')).tz_localize(open_meteo.get('timezone')).tz_convert('UTC')
            # CURRENT block
            'temperature': current.get('temperature_2m'),
            'humidity': current.get('relative_humidity_2m'),
            'wind_speed': current.get('wind_speed_10m'),
            'gust': current.get('wind_gusts_10m'),
            # DAILY block   
            'sunrise': sunrise_om,
            'sunset': sunset_om
        })
    df = pd.DataFrame(rows)  

    return df

if __name__ == '__main__':
    for file in JSON_DIR.iterdir():
        if file.suffix == '.json':
            print(transform_weather(str(file)))