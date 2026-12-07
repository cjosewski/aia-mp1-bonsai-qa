from conftest import GOOD_ITEM

from mp1.schemas import QAItem

MESSAGES = [{"role": "user", "content": "write one item"}]
TWO_STEPS = {**GOOD_ITEM, "steps": ["one", "two"]}


def test_valid_first_attempt(fake_endpoint):
    endpoint = fake_endpoint([GOOD_ITEM])
    result = endpoint.llm().call(QAItem, MESSAGES)
    assert result.valid and result.first_attempt_valid and result.error is None
    assert len(result.attempts) == 1 and result.attempts[0].completion_tokens == 50
    assert result.reported_model == "fake-model"
    request = endpoint.requests[0]
    assert request["temperature"] == 0.7 and request["model"] == "fake-model"


def test_retry_recovers_and_is_logged(fake_endpoint):
    endpoint = fake_endpoint([TWO_STEPS, GOOD_ITEM])
    result = endpoint.llm(max_attempts=2).call(QAItem, MESSAGES)
    assert result.valid and not result.first_attempt_valid
    assert [a.valid for a in result.attempts] == [False, True]
    assert "at least 3 items" in result.attempts[0].errors[0]
    assert '"one"' in result.attempts[0].raw_response


def test_malformed_json_then_exhausted(fake_endpoint):
    endpoint = fake_endpoint(["this is not JSON", TWO_STEPS])
    result = endpoint.llm(max_attempts=2).call(QAItem, MESSAGES)
    assert not result.valid and result.error is None  # a schema failure, not a transport one
    assert len(result.attempts) == 2 and not any(a.valid for a in result.attempts)
    assert len(endpoint.requests) == 2


def test_single_attempt_makes_one_request(fake_endpoint):
    endpoint = fake_endpoint([TWO_STEPS])
    result = endpoint.llm(max_attempts=1).call(QAItem, MESSAGES)
    assert not result.valid and len(endpoint.requests) == 1


def test_server_error_is_retried_then_succeeds(fake_endpoint):
    endpoint = fake_endpoint([500, GOOD_ITEM])
    result = endpoint.llm(transport_retries=2).call(QAItem, MESSAGES)
    assert result.valid and result.first_attempt_valid and result.error is None
    assert len(endpoint.requests) == 2


def test_endpoint_down_reports_error_without_raising(fake_endpoint):
    endpoint = fake_endpoint([500, 500])
    result = endpoint.llm(transport_retries=1).call(QAItem, MESSAGES)
    assert not result.valid and result.attempts == []
    assert "InternalServerError" in result.error
