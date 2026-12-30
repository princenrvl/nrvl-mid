"""Shared by the slow converters."""


class Stopped(Exception):
    """The user pressed Stop."""


def check(cancel):
    if cancel and cancel.is_set():
        raise Stopped
