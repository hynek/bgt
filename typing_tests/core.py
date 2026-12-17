import itertools
import threading

from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from typing import assert_type

import attrs

from bgt import (
    IntervalOnlyWakeup,
    Service,
    StreamService,
    SupervisedService,
    Supervisor,
    as_async_work_factory,
    as_work_factory,
)
from bgt.typing import (
    DoAsyncWork,
    DoWork,
    Loop,
    Stream,
    StreamDoWork,
    StreamFactory,
    Wakeup,
    WorkFactory,
)


def process_orders() -> bool:
    return False


async def process_orders_async() -> bool:
    return False


work: DoWork = process_orders
async_work: DoAsyncWork = process_orders_async
work_factory: WorkFactory = as_work_factory(work)
async_work_factory: WorkFactory = as_async_work_factory(async_work)


@contextmanager
def make_work() -> Generator[DoWork]:
    yield process_orders


ctx_work_factory: WorkFactory = make_work

interval_only_wakeup = IntervalOnlyWakeup()
poll_wakeup: Wakeup = interval_only_wakeup

assert_type(interval_only_wakeup.wait(1.0), bool)
interval_only_wakeup.wake()
interval_only_wakeup.close()


class NullLoop:
    has_completed_cycle: bool = False

    def run(self, stop: threading.Event) -> None:
        pass

    def wake(self) -> None:
        pass

    def close(self) -> None:
        pass


custom_loop: Loop = NullLoop()

supervisor = Supervisor.start(custom_loop, name="stats", initial_backoff=0.1)

assert_type(supervisor.is_running, bool)
assert_type(supervisor.stop(1.0), bool)

with Supervisor.start(custom_loop, name="stats") as held:
    assert_type(held, Supervisor)


class CustomWakeup:
    def wait(self, timeout: float) -> bool:
        return False

    def wake(self) -> None:
        pass

    def close(self) -> None:
        pass


custom_wakeup: Wakeup = CustomWakeup()

plain = Service.build(
    work_factory,
    name="stats",
    wakeup=custom_wakeup,
    interval=5.0,
)
plain_loop: Loop = plain

running_plain = SupervisedService.start(
    work_factory,
    name="stats",
    wakeup=IntervalOnlyWakeup(),
    interval=5.0,
    initial_backoff=0.1,
)

assert_type(running_plain.is_running, bool)
assert_type(running_plain.stop(5.0), bool)

with SupervisedService.start(
    make_work, name="stats", wakeup=IntervalOnlyWakeup()
) as plain_handle:
    assert_type(plain_handle, SupervisedService)


def noop_stream_dowork(batch: int) -> None:
    """Function-based stream callback"""


stream_work_func: StreamDoWork[int] = noop_stream_dowork


class Callback:
    """Class-based stream callback"""

    def __call__(self, batch: int) -> None:
        pass


stream_work_cls: StreamDoWork[int] = Callback()


def counter(
    start: int = 0, step: int = 1
) -> Callable[[threading.Event], Iterable[int]]:
    """Function-based stream factory"""

    def inner(stop: threading.Event) -> Iterable[int]:
        """Stream that counts until stop event is set"""
        for num in itertools.count(start, step):
            if stop.is_set():
                break
            yield num

    return inner


function_stream: StreamFactory[int] = counter()


@attrs.define
class Counter:
    """Class-based stream factory"""

    start: int = 0
    step: int = 1

    def __call__(self, stop: threading.Event) -> Stream[int]:
        for num in itertools.count(self.start, self.step):
            if stop.is_set():
                break
            yield num


cls_stream: StreamFactory[int] = Counter()


func_stream_svc: StreamService[int] = StreamService.build(
    function_stream,
    stream_work_func,
    name="Function-based stream service",
)

cls_stream_svc: StreamService[int] = StreamService.build(
    cls_stream,
    stream_work_cls,
    name="Class-based stream service",
)
