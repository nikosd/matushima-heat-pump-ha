"""Reconnect helpers."""
from custom_components.matushima_heat_pump.listener import RETRY_MAX, describe_error


def test_describe_error_timeout_without_message():
    assert describe_error(TimeoutError()) == "no answer (timeout)"


def test_describe_error_keeps_os_error_text():
    err = OSError(113, "Connect call failed ('192.168.0.102', 8899)")
    assert describe_error(err).startswith("OSError: [Errno 113]")


def test_describe_error_names_bare_exceptions():
    assert describe_error(ConnectionResetError()) == "ConnectionResetError"


def test_retry_interval_capped_at_a_minute():
    assert RETRY_MAX <= 60
