"""Kayıtlı cevaplar üzerinde, eski puanları değiştirmeyen ek seçim incelemesi."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from benchmark_snapshot import snapshot_questions
from evaluation_report import get_result_group_keys, get_run_results
from models import Question, Run
from scoring import bootstrap_grouped_accuracy_interval, parse_leading_choice

ANALYSIS_VERSION = "choice-analysis-v2"
PARSER_RULE = "leading-choice-v2"


def analyze_saved_choices(db: Session, run_id: int) -> dict:
    rows = get_run_results(db, run_id)  # Tamamlanmamış koşu raporlanmaz.
    run = db.get(Run, run_id)
    settings = run.settings or {}
    if not rows or settings.get("parser_rule") != "single-letter-v1":
        raise ValueError("Kayıtlı single-letter-v1 sonuçları gerekli.")
    repetitions = settings.get("bootstrap_repetitions")
    seed = settings.get("bootstrap_seed")
    if type(repetitions) is not int or repetitions < 100 or type(seed) is not int:
        raise ValueError("Kayıtlı bootstrap ayarları gerekli.")
    source_questions = list(
        db.scalars(
            select(Question)
            .where(Question.benchmark_id == run.benchmark_id)
            .order_by(Question.id)
        )
    )
    if any(
        settings.get(name) != value
        for name, value in snapshot_questions(source_questions).items()
    ):
        raise ValueError("Koşunun kaynak veya istem hash bilgileri eşleşmiyor.")
    questions = {question.id: question for question in source_questions}
    group_keys = get_result_group_keys(db, run, rows)
    groups = {}
    results = []
    for row in rows:
        question = questions[row["question_id"]]
        if (
            not isinstance(question.choices, list)
            or not 3 <= len(question.choices) <= 5
        ):
            raise ValueError("Soru seçenekleri geçersiz.")
        labels = "ABCDE"[: len(question.choices)]
        if question.expected_answer not in labels or len(question.expected_answer) != 1:
            raise ValueError("Doğru seçenek geçersiz.")
        predicted = parse_leading_choice(row["response"], labels)
        score = int(predicted == row["expected"])
        groups.setdefault(group_keys[row["question_id"]], []).append(score)
        results.append(
            {
                "question_id": row["question_id"],
                "answer_id": row["answer_id"],
                "source_id": row["source_id"],
                "response": row["response"],
                "expected": row["expected"],
                "extracted_choice": predicted,
                "selection_accuracy": score,
                "selection_extractable": predicted is not None,
                "original_accuracy": row["accuracy"],
                "original_format_valid": row["format_valid"],
            }
        )
    total = len(results)
    correct = sum(row["selection_accuracy"] for row in results)
    unresolved = sum(not row["selection_extractable"] for row in results)
    return {
        "analysis_version": ANALYSIS_VERSION,
        "parser_rule": PARSER_RULE,
        "post_hoc": True,
        "protocol_amendment_date": "2026-11-12",
        "run_id": run_id,
        "model_id": run.model_id,
        "benchmark_id": run.benchmark_id,
        "original_run_settings": settings,
        "total": total,
        "correct": correct,
        "wrong": total - correct - unresolved,
        "unresolved": unresolved,
        "selection_accuracy": correct / total,
        "unresolved_rate": unresolved / total,
        "original_strict_accuracy": sum(row["accuracy"] for row in rows) / total,
        "original_strict_format_valid_rate": sum(row["format_valid"] for row in rows)
        / total,
        "confidence_interval": bootstrap_grouped_accuracy_interval(
            list(groups.values()), repetitions=repetitions, seed=seed
        ),
        "bootstrap_repetitions": repetitions,
        "bootstrap_seed": seed,
        "bootstrap_grouping": settings.get("bootstrap_grouping", "passage"),
        "group_count": len(groups),
        "accuracy_denominator": "all_questions_including_unresolved",
        "notes": [
            "Yerel pilot sonuçları görüldükten sonra tanımlanan protokol değişikliğidir; bu durum açıkça raporlanır.",
            "Eski Run, Answer ve Score kayıtları değiştirilmedi; model çağrısı yapılmadı.",
            "Kural bütün sağlayıcılarda aynıdır; doğru cevap, seçim çıkarma fonksiyonuna verilmez.",
            "Yalnızca baştaki açık harf seçimi okunur; açıklamanın anlamı veya doğruluğu çözümlenmez.",
            "Belirsiz seçimler paydada kalır ve sıfır puan alır.",
            "Katı tek-harf biçim uyumu seçim doğruluğundan ayrı raporlanır.",
        ],
        "answers": results,
    }
