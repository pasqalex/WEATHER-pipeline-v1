import logging
import functools
import time
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

def timeit_decorator(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        logger.info(f"START [{function.__name__}]:")

        counter = time.perf_counter()
        started_at = datetime.now(timezone.utc)

        logger.info(f'Function [{function.__name__}] started at {started_at}')

        try:
            result = function(*args, **kwargs)
        finally:
            logger.info(
                f'Function [{function.__name__}] finished at '
                f'{datetime.now(timezone.utc).isoformat()} in {time.perf_counter() - counter:.4f} seconds'
                )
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
                        raise
                    time.sleep(delay)
        return wrapper
    return decorator

def handle_error(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Exception as e:
            logger.error(f'Function: [{function.__name__}] failed with error: [{type(e).__name__}]')
            raise
    return wrapper