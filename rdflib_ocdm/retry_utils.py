#!/usr/bin/python

# SPDX-FileCopyrightText: 2023-2026 Arcangelo Massari <arcangelo.massari@unibo.it>
#
# SPDX-License-Identifier: ISC

from __future__ import annotations

import logging
import random
import time
from typing import Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


def execute_with_retry(
    func: Callable[..., T],
    *args: object,
    max_retries: int = 5,
    base_wait_time: float = 1,
    **kwargs: object,
) -> T:
    """
    A function that executes the given function with retry logic
    and exponential backoff. This is useful when you can't use the
    decorator directly.

    :param func: The function to execute with retry logic
    :param args: Positional arguments to pass to the function
    :param max_retries: Maximum number of retry attempts before
      giving up
    :param base_wait_time: Initial wait time in seconds, which will
      be increased exponentially
    :param kwargs: Keyword arguments to pass to the function
    :return: The result of the function call
    """
    retry_count = 0

    while retry_count <= max_retries:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            retry_count += 1
            if retry_count <= max_retries:
                # Calculate wait time with exponential backoff and some randomness
                wait_time = (base_wait_time * (2 ** (retry_count - 1))) + (
                    random.random() * 0.5
                )

                logger.warning(
                    "Query attempt %d/%d failed: %s. Retrying in %.2f seconds",
                    retry_count,
                    max_retries,
                    e,
                    wait_time,
                )
                time.sleep(wait_time)
            else:
                raise ValueError(f"Failed after {max_retries} attempts: {e}")
    raise ValueError(f"Failed after {max_retries} attempts")
