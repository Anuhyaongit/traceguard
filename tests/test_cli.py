import pytest

from traceguard import cli


def parse(*argv):
    return cli.build_request(cli.build_parser().parse_args(argv))


def test_message_with_order_details():
    request = parse("Refund please", "--order-id", "NL-1", "--days-since-delivery", "0")
    assert request.order.order_id == "NL-1"
    assert request.order.days_since_delivery == 0


def test_message_without_order_details():
    assert parse("Where is my package?").order is None


def test_scenario_loads_only_the_input():
    request = parse("--scenario", "REFUND-DAY-31")
    assert request.order.days_since_delivery == 31
    assert "expected" not in request.model_dump()


def test_missing_key_gives_a_helpful_message(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(cli, "load_dotenv", lambda path: None)
    assert cli.main(["Hello"]) == 2
    assert "ANTHROPIC_API_KEY is not set" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv", [["--scenario", "NOPE"], [""], ["Hi", "--days-since-delivery=-1"]]
)
def test_bad_input_exits_cleanly(argv, capsys):
    assert cli.main(argv) == 2
    assert capsys.readouterr().err
