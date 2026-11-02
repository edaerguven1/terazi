import os

from database import SessionLocal
from evaluation_runner import evaluate_run
from model_client import AigencyClient


def main() -> None:
    client = AigencyClient(
        base_url=os.environ["AIGENCY_BASE_URL"],
        token=os.environ["AIGENCY_API_TOKEN"],
        assistant_id=int(os.environ["AIGENCY_ASSISTANT_ID"]),
    )

    answer_ids = evaluate_run(
        session_factory=SessionLocal,
        client=client,
    )

    if not answer_ids:
        print("Bu asistan için kuyrukta uygun iş yok.")
        return

    print("Koşu tamamlandı.")
    print("İşlenen cevap sayısı:", len(answer_ids))


if __name__ == "__main__":
    main()
