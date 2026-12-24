import scorecard


def result(listeners, replies):
    return {
        "listeners": listeners,
        "longest_silence": 2.0,
        "dead_air": {"host": 0.0, "cohost": 1.0},
        "reply_times": replies,
    }


def test_compares_builds_across_shows(tmp_path):
    path = tmp_path / "shows.csv"
    scorecard.save("pipeline", result(900, [1.0, 1.2]), path)
    scorecard.save("pipeline", result(700, [3.0]), path)
    scorecard.save("speech-to-speech", result(0, []), path)

    _, pipeline, speech = scorecard.compare(path).splitlines()
    assert pipeline.split() == ["pipeline", "2", "3", "1.20s", "3.00s", "800"]
    assert speech.split() == ["speech-to-speech", "1", "0", "-", "-", "0"]


def test_says_so_when_there_are_no_shows(tmp_path):
    assert "No shows yet" in scorecard.compare(tmp_path / "shows.csv")
