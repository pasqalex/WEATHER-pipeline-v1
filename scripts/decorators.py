import logging
import functools
import time

logger = logging.getLogger(__name__)

def timeit_decorator(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        logger.info(f"START {function.__name__}:")

        start_time = time.perf_counter()

        try:
            result = function(*args, **kwargs)
        finally:
            logger.info(f'Function [{function.__name__}] finished in {time.perf_counter() - start_time:.4f} seconds')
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