from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from evaluation_runner import select_queued_run
from models import Benchmark, Model, Run


def test_second_connection_skips_locked_run(db_engine):
    assistant_id = 987654

    with Session(db_engine) as db:
        model = Model(
            name="Kilit testi modeli",
            provider="aigency",
            assistant_id=assistant_id,
        )
        benchmark = Benchmark(name="Kilit testi seti")

        db.add_all([model, benchmark])
        db.flush()

        first_run = Run(
            model_id=model.id,
            benchmark_id=benchmark.id,
            status="queued",
        )
        second_run = Run(
            model_id=model.id,
            benchmark_id=benchmark.id,
            status="queued",
        )

        db.add_all([first_run, second_run])
        db.flush()

        model_id = model.id
        benchmark_id = benchmark.id
        first_id = first_run.id
        second_id = second_run.id

        db.commit()

    try:
        with (
            Session(db_engine) as first_db,
            Session(db_engine) as second_db,
        ):
            selected_first = select_queued_run(
                first_db,
                assistant_id,
            )

            assert selected_first.id == first_id

            second_db.execute(text("SET LOCAL lock_timeout = '2s'"))

            selected_second = select_queued_run(
                second_db,
                assistant_id,
            )

            assert selected_second.id == second_id
            second_db.rollback()

            selected_first.status = "running"
            first_db.commit()

            selected_after_commit = select_queued_run(
                second_db,
                assistant_id,
            )

            assert selected_after_commit.id == second_id

    finally:
        with Session(db_engine) as db:
            db.execute(delete(Run).where(Run.id.in_([first_id, second_id])))
            db.execute(delete(Model).where(Model.id == model_id))
            db.execute(delete(Benchmark).where(Benchmark.id == benchmark_id))
            db.commit()
