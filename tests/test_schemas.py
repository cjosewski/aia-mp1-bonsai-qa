import pytest
from conftest import GOOD_ITEM
from pydantic import ValidationError

from mp1.schemas import DIMENSIONS, LabelRecord, QAItem


def test_good_item_validates_and_strips():
    item = QAItem(**{**GOOD_ITEM, "question": "  How do I add a door?  "})
    assert item.question == "How do I add a door?"
    assert len(item.model_dump()) == 7


@pytest.mark.parametrize(
    "change",
    [
        {"steps": ["one", "two"]},  # fewer than three steps
        {"tools_required": []},
        {"tips": []},
        {"safety_info": "   "},
        {"question": ""},
        {"steps": ["one", " ", "three"]},  # blank entry
    ],
)
def test_schema_rules_reject(change):
    with pytest.raises(ValidationError):
        QAItem(**{**GOOD_ITEM, **change})


def test_missing_field_rejected_and_extra_field_ignored():
    partial = {k: v for k, v in GOOD_ITEM.items() if k != "tips"}
    with pytest.raises(ValidationError):
        QAItem(**partial)
    assert "difficulty" not in QAItem(**{**GOOD_ITEM, "difficulty": "easy"}).model_dump()


def test_label_record_overall_must_match_dimensions():
    labels = {name: 1 for name in DIMENSIONS}
    record = LabelRecord(trace_id="run-001", labeler="human", overall_pass=True, **labels)
    assert record.overall_pass and record.timestamp
    with pytest.raises(ValidationError):
        LabelRecord(trace_id="run-001", labeler="human", overall_pass=False, **labels)
    labels["tip_usefulness"] = 0
    with pytest.raises(ValidationError):
        LabelRecord(trace_id="run-001", labeler="llm_judge", overall_pass=True, **labels)
    with pytest.raises(ValidationError):
        LabelRecord(
            trace_id="run-001", labeler="human", overall_pass=False, **{**labels, "tool_realism": 2}
        )
