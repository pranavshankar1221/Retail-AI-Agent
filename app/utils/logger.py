import logging
import sys
import time
from functools import wraps
from typing import Callable, Any
from app.config import settings


def setup_logger(name: str = "retailpilot") -> logging.Logger:
    """
    Configures and returns a structured Python logger for production logging.
    """
    logger = logging.getLogger(name)
    
    if not logger.handlers:
        logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


logger = setup_logger()


def log_agent_execution(agent_name: str) -> Callable:
    """
    Decorator to automatically log Agent/Task execution lifecycle:
    Start, End, Execution Time in seconds, Errors, and Warnings.
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.perf_counter()
            logger.info(f"[{agent_name}] Started execution...")
            try:
                result = await func(*args, **kwargs)
                elapsed = time.perf_counter() - start_time
                logger.info(f"[{agent_name}] Finished successfully in {elapsed:.3f} seconds.")
                return result
            except Exception as e:
                elapsed = time.perf_counter() - start_time
                logger.error(f"[{agent_name}] Failed after {elapsed:.3f}s with error: {str(e)}", exc_info=True)
                raise e

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.perf_counter()
            logger.info(f"[{agent_name}] Started execution...")
            try:
                result = func(*args, **kwargs)
                elapsed = time.perf_counter() - start_time
                logger.info(f"[{agent_name}] Finished successfully in {elapsed:.3f} seconds.")
                return result
            except Exception as e:
                elapsed = time.perf_counter() - start_time
                logger.error(f"[{agent_name}] Failed after {elapsed:.3f}s with error: {str(e)}", exc_info=True)
                raise e

        import inspect
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator
