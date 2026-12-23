import pytest

from meter import Meter, Rules


@pytest.fixture
def meter():
    meter = Meter(
        Rules(
            show_seconds=60, grace_seconds=1, lost_per_second=100, gained_per_second=5
        )
    )
    meter.start(100)
    return meter


def test_a_short_pause_is_free(meter):
    meter.talk("host", True, 100)
    meter.talk("host", False, 102)
    assert meter.snapshot(102.9).listeners == 1010


def test_long_silence_costs_listeners_and_names_who_was_expected(meter):
    meter.talk("host", True, 100)
    meter.talk("host", False, 102)
    result = meter.snapshot(105)
    assert result.listeners == 1010 - 200
    assert result.waiting_for == "cohost"
    assert result.dead_air == {"host": 0, "cohost": pytest.approx(2)}


def test_after_the_cohost_speaks_the_host_is_up(meter):
    meter.talk("cohost", True, 100)
    meter.talk("cohost", False, 101)
    assert meter.snapshot(101.5).waiting_for == "host"


def test_late_news_rewrites_the_score(meter):
    meter.talk("host", True, 100)
    assert meter.snapshot(104).listeners == 1020
    meter.talk("host", False, 102)  # we find out at 104 that they stopped at 102
    assert meter.snapshot(104).listeners == 1010 - 100


def test_overlap_is_not_silence(meter):
    meter.talk("cohost", True, 100)
    meter.talk("host", True, 103)
    meter.talk("cohost", False, 104)
    result = meter.snapshot(110)
    assert result.talking == ["host"]
    assert result.longest_silence == 0


def test_the_show_ends_when_nobody_is_listening(meter):
    result = meter.snapshot(150)
    assert result.finished
    assert result.listeners == 0
    assert result.longest_silence == pytest.approx(11)


def test_the_show_ends_on_time(meter):
    meter.talk("host", True, 100)
    result = meter.snapshot(500)
    assert result.finished
    assert result.elapsed == 60
    assert result.listeners == 1300


def test_a_silence_before_the_show_is_free(meter):
    meter.talk("cohost", True, 90)
    meter.talk("cohost", False, 95)
    result = meter.snapshot(100.5)
    assert result.listeners == 1000
    assert result.waiting_for == "host"
