"""Üretim yapmadan, kayıtlı sorular için çevrimdışı bağlam ön kontrolü."""

import argparse
import json
from pathlib import Path

from sqlalchemy import select
from transformers import AutoTokenizer

from database import SessionLocal
from local_model_client import LOCAL_GENERATION_SETTINGS
from local_model_config import load_local_model_config
from models import Benchmark, Question
from question_prompts import build_question_prompt
from run_validation import MORPHOLOGY_MAX_TOKENS

TOKENIZER_REPOSITORY = "ecloudtech/Erk-14B"


def check_prompt(tokenizer, template, prompt, context_size, output_tokens):
    token_ids = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}],
        chat_template=template,
        tokenize=True,
        add_generation_prompt=True,
        return_dict=False,
    )
    prompt_tokens = len(token_ids)
    return {
        "prompt_tokens": prompt_tokens,
        "required_tokens": prompt_tokens + output_tokens,
        "fits": prompt_tokens + output_tokens <= context_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-id", type=int, action="append", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    config = load_local_model_config(root / "config/yerel_erk.json", root)
    template = (root / config["chat_template_file"]).read_text(encoding="utf-8")
    tokenizer = AutoTokenizer.from_pretrained(
        TOKENIZER_REPOSITORY,
        revision=config["chat_template_source_revision"],
        trust_remote_code=False,
        local_files_only=True,
    )
    output_budgets = {
        "reading": LOCAL_GENERATION_SETTINGS["max_tokens"],
        "morphology": MORPHOLOGY_MAX_TOKENS,
    }
    rows = []
    with SessionLocal() as db:
        for benchmark_id in dict.fromkeys(args.benchmark_id):
            benchmark = db.get(Benchmark, benchmark_id)
            if benchmark is None:
                raise ValueError(f"Kıyaslama seti bulunamadı: {benchmark_id}.")
            questions = db.scalars(
                select(Question)
                .where(Question.benchmark_id == benchmark_id)
                .order_by(Question.id)
            ).all()
            if not questions:
                raise ValueError(f"Kıyaslama setinde soru yok: {benchmark_id}.")
            checked = []
            for question in questions:
                checked.append(
                    {
                        "question_id": question.id,
                        "source_id": question.source_id,
                        "reserved_output_tokens": output_budgets[question.task_type],
                        **check_prompt(
                            tokenizer,
                            template,
                            build_question_prompt(question),
                            config["context_size"],
                            output_budgets[question.task_type],
                        ),
                    }
                )
            overflow = [item for item in checked if not item["fits"]]
            print(
                f"Set {benchmark_id}: {len(checked)} soru; "
                f"en uzun istem {max(item['prompt_tokens'] for item in checked)} token; "
                f"taşan {len(overflow)}."
            )
            for item in overflow:
                print(
                    f"  Soru {item['question_id']} | {item['source_id']} | "
                    f"gerekli: {item['required_tokens']}"
                )
            rows.append({"benchmark_id": benchmark_id, "questions": checked})

    report = {
        "method": "hf-tokenizer-chat-template-preflight-v2",
        "tokenizer_repository": TOKENIZER_REPOSITORY,
        "tokenizer_revision": config["chat_template_source_revision"],
        "chat_template_sha256": config["chat_template_sha256"],
        "context_size": config["context_size"],
        "reserved_output_tokens_by_task": output_budgets,
        "benchmarks": rows,
    }
    if args.output:
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print("Rapor:", args.output.resolve())
    print("Model çağrısı ve veritabanı değişikliği yapılmadı.")
    print(
        "Bu HF tokenizer ile ön kontroldür; çalışan llama.cpp sunucusunun "
        "şablon uygulaması ve token sayımı ayrıca doğrulanmalıdır."
    )


if __name__ == "__main__":
    main()
