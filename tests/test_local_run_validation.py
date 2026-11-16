import pytest

from models import Model, Question, Run
from run_validation import RunConfigurationError, validate_run_configuration


def test_local_model_run_is_accepted(session_factory, question_ids):
    model_id, _, run_id, question_id = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "llama_cpp"
        model.assistant_id = None
        model.model_identifier = "erk-14b-q4_k_m"

        question = db.get(Question, question_id)
        question.passage = "Ankara, Türkiye'nin başkentidir."
        question.choices = ["İstanbul", "Ankara", "İzmir", "Bursa"]
        question.expected_answer = "B"

        run = db.get(Run, run_id)

        result = validate_run_configuration(db, run)

        assert question_id in result


def test_local_run_rejects_different_model(session_factory, question_ids):
    model_id, _, run_id, _ = question_ids

    with session_factory.begin() as db:
        model = db.get(Model, model_id)
        model.provider = "llama_cpp"
        model.assistant_id = None
        model.model_identifier = "erk-14b-q4_k_m"

        run = db.get(Run, run_id)

        with pytest.raises(
            RunConfigurationError,
            match="Koşunun modeli istemciyle eşleşmiyor",
        ):
            validate_run_configuration(
                db,
                run,
                model_identifier="baska-model",
            )
