from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MorphologyQuestion:
    source_id: str
    category: str
    task: str
    stem: str
    choices: tuple[str, ...]
    correct_index: int
    is_real: bool
    pronunciation: str | None = None


def convert_turkmorfbench_record(
    record: dict[str, Any],
    source_id: str,
) -> MorphologyQuestion:
    choices = record["secenek"]
    correct_index = record["altin_sira"]

    if not isinstance(choices, list) or not 3 <= len(choices) <= 5:
        raise ValueError("Üç ile beş arasında seçenek gerekli.")

    if any(not isinstance(choice, str) or not choice.strip() for choice in choices):
        raise ValueError("Seçenekler dolu metinlerden oluşmalı.")

    if type(correct_index) is not int or not 0 <= correct_index < len(choices):
        raise ValueError("Doğru seçenek konumu geçersiz.")

    if choices[correct_index] != record["altin"]:
        raise ValueError("Doğru seçenek ile altın cevap eşleşmiyor.")

    return MorphologyQuestion(
        source_id=source_id,
        category=record["kova"],
        task=record["gorev"],
        stem=record["govde"],
        choices=tuple(choices),
        correct_index=correct_index,
        is_real=record["gercek"],
        pronunciation=record.get("okunus"),
    )


def get_morphology_instruction(
    question: MorphologyQuestion,
) -> str:
    if question.category == "istisna_ozel_ad" and question.task == "yonelme":
        return "Verilen özel ada yönelme hâli eki getir."

    noun_instructions = {
        "belirtme": "Verilen ada belirtme hâli eki getir.",
        "yonelme": "Verilen ada yönelme hâli eki getir.",
        "bulunma": "Verilen ada bulunma hâli eki getir.",
        "ayrilma": "Verilen ada ayrılma hâli eki getir.",
        "tamlayan": "Verilen ada tamlayan hâli eki getir.",
        "vasita": "Verilen ada vasıta hâli eki getir.",
    }

    supported_tasks = {
        "ad_cekimi": set(noun_instructions),
        "istisna_unlu_dusmesi": {"belirtme"},
        "istisna_uyum_kirici": {"belirtme"},
        "istisna_ikizlesme": {"belirtme"},
        "istisna_kaynastirma_istisna": {"tamlayan"},
    }

    if question.task in supported_tasks.get(question.category, set()):
        return noun_instructions[question.task]

    contextual_instructions = {
        "istisna_kisaltma": {
            "belirtme": "Verilen kısaltmaya belirtme hâli eki getir.",
            "tamlayan": "Verilen kısaltmaya tamlayan hâli eki getir.",
        },
        "istisna_sayi": {
            "belirtme": "Verilen sayıya belirtme hâli eki getir.",
            "yonelme": "Verilen sayıya yönelme hâli eki getir.",
            "bulunma": "Verilen sayıya bulunma hâli eki getir.",
        },
        "istisna_birlesik_isim": {
            "yonelme": "Verilen birleşik isme yönelme hâli eki getir.",
        },
        "fiil_cekimi": {
            "genis": (
                "Verilen fiili geniş zamanda, olumlu, birinci tekil kişide çekimle."
            ),
            "olumsuz_genis": (
                "Verilen fiili geniş zamanda, olumsuz, birinci tekil kişide çekimle."
            ),
        },
        "cati": {
            "edilgen": (
                "Verilen fiil gövdesini edilgen çatıya dönüştür. "
                "Zaman veya kişi eki ekleme."
            ),
            "ettirgen": (
                "Verilen fiil gövdesini ettirgen çatıya dönüştür. "
                "Zaman veya kişi eki ekleme."
            ),
        },
    }
    instruction = contextual_instructions.get(question.category, {}).get(question.task)

    if instruction is not None:
        return instruction

    noun_slot_instructions = {
        "tek-1t-bulunma": (
            "Verilen adı tekil tut, birinci tekil kişi iyelik eki "
            "ve bulunma hâli eki getir."
        ),
        "tek-1t-yonelme": (
            "Verilen adı tekil tut, birinci tekil kişi iyelik eki "
            "ve yönelme hâli eki getir."
        ),
        "tek-3t-ayrilma": (
            "Verilen adı tekil tut, üçüncü tekil kişi iyelik eki "
            "ve ayrılma hâli eki getir."
        ),
        "tek-3t-belirtme": (
            "Verilen adı tekil tut, üçüncü tekil kişi iyelik eki "
            "ve belirtme hâli eki getir."
        ),
        "tek-3t-bulunma": (
            "Verilen adı tekil tut, üçüncü tekil kişi iyelik eki "
            "ve bulunma hâli eki getir."
        ),
        "tek-3t-yonelme": (
            "Verilen adı tekil tut, üçüncü tekil kişi iyelik eki "
            "ve yönelme hâli eki getir."
        ),
        "cog-3t-bulunma": (
            "Verilen adı çoğul yap, üçüncü tekil kişi iyelik eki "
            "ve bulunma hâli eki getir."
        ),
        "cog-3t-yonelme": (
            "Verilen adı çoğul yap, üçüncü tekil kişi iyelik eki "
            "ve yönelme hâli eki getir."
        ),
        "cog-1c-bulunma": (
            "Verilen adı çoğul yap, birinci çoğul kişi iyelik eki "
            "ve bulunma hâli eki getir."
        ),
        "cog-1c-ayrilma": (
            "Verilen adı çoğul yap, birinci çoğul kişi iyelik eki "
            "ve ayrılma hâli eki getir."
        ),
    }

    if question.category == "ad_yuva":
        instruction = noun_slot_instructions.get(question.task)

        if instruction is not None:
            return instruction

    derivational_suffixes = {
        "lik": "-lık",
        "ci": "-cı",
        "li": "-lı",
        "siz": "-sız",
        "sal": "-sal",
        "les": "-laş",
        "le": "-la",
    }
    if question.category == "yapim_eki":
        suffix = derivational_suffixes.get(question.task)
        if suffix is not None:
            return f"Verilen ada {suffix} yapım ekinin uygun biçimini getir."

    chain_steps = (
        "çokluk eki",
        "birinci çoğul kişi iyelik eki",
        "bulunma hâli eki",
        "-ki ilgi eki",
        "tekrar çokluk eki",
        "ayrılma hâli eki",
        "rivayet eki",
        "ikinci çoğul kişi eki",
    )
    chain_depths = {f"derinlik_{depth}": depth for depth in range(1, 9)}
    if question.category == "ek_zinciri":
        depth = chain_depths.get(question.task)
        if depth is not None:
            steps = ", ".join(chain_steps[:depth])
            return f"Verilen gövdeye sırasıyla {steps} getir."

    raise ValueError("Bu kategori ve görev için istem açıklaması tanımlı değil.")
