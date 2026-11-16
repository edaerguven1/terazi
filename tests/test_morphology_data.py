import pytest

from morphology_data import (
    MorphologyQuestion,
    convert_turkmorfbench_record,
    get_morphology_instruction,
)


def test_convert_turkmorfbench_preserves_question():
    record = {
        "kimlik": "06e56260f0cb",
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka", "Kırığ'a"],
        "altin_sira": 1,
        "gercek": True,
        "okunus": None,
    }
    source_id = "turkmorfbench:3.8.0:cekirdek:06e56260f0cb"

    question = convert_turkmorfbench_record(record, source_id)

    assert question.source_id == source_id
    assert question.category == "istisna_ozel_ad"
    assert question.task == "yonelme"
    assert question.stem == "Kırık"
    assert question.choices == (
        "Kırık'e",
        "Kırık'a",
        "Kırıka",
        "Kırığ'a",
    )
    assert question.correct_index == 1
    assert question.choices[question.correct_index] == "Kırık'a"
    assert question.is_real is True
    assert question.pronunciation is None


@pytest.mark.parametrize(
    "choices",
    [
        ["Kırık'e", "Kırık'a", "Kırıka"],
        ["Kırık'e", "Kırık'a", "Kırıka", "Kırığ'a", "Kırık'ı"],
    ],
)
def test_convert_turkmorfbench_accepts_variable_choices(choices):
    record = {
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": "Kırık'a",
        "secenek": choices,
        "altin_sira": 1,
        "gercek": True,
    }

    question = convert_turkmorfbench_record(record, "test:variable")

    assert question.choices == tuple(choices)
    assert question.correct_index == 1
    assert question.pronunciation is None


@pytest.mark.parametrize(
    ("correct_index", "gold", "message"),
    [
        (-1, "Kırık'a", "konumu geçersiz"),
        (True, "Kırık'a", "konumu geçersiz"),
        (1, "Kırıka", "altın cevap eşleşmiyor"),
    ],
)
def test_convert_turkmorfbench_rejects_invalid_gold(
    correct_index,
    gold,
    message,
):
    record = {
        "kova": "istisna_ozel_ad",
        "gorev": "yonelme",
        "govde": "Kırık",
        "altin": gold,
        "secenek": ["Kırık'e", "Kırık'a", "Kırıka"],
        "altin_sira": correct_index,
        "gercek": True,
    }

    with pytest.raises(ValueError, match=message):
        convert_turkmorfbench_record(record, "test:invalid")


@pytest.mark.parametrize(
    ("category", "task"),
    [
        ("ad_cekimi", "bilinmeyen"),
        ("istisna_ozel_ad", "belirtme"),
        ("istisna_unlu_dusmesi", "yonelme"),
        ("istisna_uyum_kirici", "tamlayan"),
        ("istisna_ikizlesme", "bulunma"),
        ("istisna_kaynastirma_istisna", "belirtme"),
        ("ad_yuva", "tek-2t-bulunma"),
        ("ad_yuva", "bulunma"),
        ("ad_cekimi", "tek-1t-bulunma"),
        ("istisna_kisaltma", "yonelme"),
        ("istisna_sayi", "tamlayan"),
        ("istisna_birlesik_isim", "belirtme"),
        ("fiil_cekimi", "edilgen"),
        ("fiil_cekimi", "gecmis"),
        ("cati", "genis"),
        ("yapim_eki", "bilinmeyen"),
        ("ek_zinciri", "derinlik_0"),
        ("ek_zinciri", "derinlik_9"),
        ("ek_zinciri", "derinlik_01"),
        ("ek_zinciri", "lik"),
    ],
)
def test_instruction_rejects_unsupported_tasks(category, task):
    question = MorphologyQuestion(
        source_id="test:unsupported",
        category=category,
        task=task,
        stem="Kırık",
        choices=("Kırık'e", "Kırık'a", "Kırıka"),
        correct_index=1,
        is_real=True,
    )

    with pytest.raises(ValueError, match="istem açıklaması tanımlı değil"):
        get_morphology_instruction(question)


def test_instruction_supports_proper_noun_dative():
    question = MorphologyQuestion(
        source_id="test:supported",
        category="istisna_ozel_ad",
        task="yonelme",
        stem="Kırık",
        choices=("Kırık'e", "Kırık'a", "Kırıka"),
        correct_index=1,
        is_real=True,
    )

    assert get_morphology_instruction(question) == (
        "Verilen özel ada yönelme hâli eki getir."
    )


@pytest.mark.parametrize(
    ("task", "expected_instruction"),
    [
        ("belirtme", "Verilen ada belirtme hâli eki getir."),
        ("yonelme", "Verilen ada yönelme hâli eki getir."),
        ("bulunma", "Verilen ada bulunma hâli eki getir."),
        ("ayrilma", "Verilen ada ayrılma hâli eki getir."),
        ("tamlayan", "Verilen ada tamlayan hâli eki getir."),
        ("vasita", "Verilen ada vasıta hâli eki getir."),
    ],
)
def test_instruction_supports_noun_cases(task, expected_instruction):
    question = MorphologyQuestion(
        source_id="test:noun-case",
        category="ad_cekimi",
        task=task,
        stem="ev",
        choices=("evi", "eve", "evde"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == expected_instruction


@pytest.mark.parametrize(
    ("category", "task", "expected_instruction"),
    [
        (
            "istisna_unlu_dusmesi",
            "belirtme",
            "Verilen ada belirtme hâli eki getir.",
        ),
        (
            "istisna_uyum_kirici",
            "belirtme",
            "Verilen ada belirtme hâli eki getir.",
        ),
        (
            "istisna_ikizlesme",
            "belirtme",
            "Verilen ada belirtme hâli eki getir.",
        ),
        (
            "istisna_kaynastirma_istisna",
            "tamlayan",
            "Verilen ada tamlayan hâli eki getir.",
        ),
    ],
)
def test_instruction_supports_noun_exceptions(category, task, expected_instruction):
    question = MorphologyQuestion(
        source_id="test:noun-exception",
        category=category,
        task=task,
        stem="örnek",
        choices=("birinci", "ikinci", "üçüncü"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == expected_instruction


@pytest.mark.parametrize(
    ("task", "number_instruction", "possessive", "case"),
    [
        ("tek-1t-bulunma", "tekil tut", "birinci tekil", "bulunma"),
        ("tek-1t-yonelme", "tekil tut", "birinci tekil", "yönelme"),
        ("tek-3t-ayrilma", "tekil tut", "üçüncü tekil", "ayrılma"),
        ("tek-3t-belirtme", "tekil tut", "üçüncü tekil", "belirtme"),
        ("tek-3t-bulunma", "tekil tut", "üçüncü tekil", "bulunma"),
        ("tek-3t-yonelme", "tekil tut", "üçüncü tekil", "yönelme"),
        ("cog-3t-bulunma", "çoğul yap", "üçüncü tekil", "bulunma"),
        ("cog-3t-yonelme", "çoğul yap", "üçüncü tekil", "yönelme"),
        ("cog-1c-bulunma", "çoğul yap", "birinci çoğul", "bulunma"),
        ("cog-1c-ayrilma", "çoğul yap", "birinci çoğul", "ayrılma"),
    ],
)
def test_instruction_supports_noun_slots(task, number_instruction, possessive, case):
    question = MorphologyQuestion(
        source_id="test:noun-slot",
        category="ad_yuva",
        task=task,
        stem="ev",
        choices=("evimde", "evlerimizden", "evlerine"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == (
        f"Verilen adı {number_instruction}, {possessive} kişi iyelik eki "
        f"ve {case} hâli eki getir."
    )


@pytest.mark.parametrize(
    ("category", "task", "expected_instruction"),
    [
        ("istisna_kisaltma", "belirtme", "Verilen kısaltmaya belirtme hâli eki getir."),
        ("istisna_kisaltma", "tamlayan", "Verilen kısaltmaya tamlayan hâli eki getir."),
        ("istisna_sayi", "belirtme", "Verilen sayıya belirtme hâli eki getir."),
        ("istisna_sayi", "yonelme", "Verilen sayıya yönelme hâli eki getir."),
        ("istisna_sayi", "bulunma", "Verilen sayıya bulunma hâli eki getir."),
        (
            "istisna_birlesik_isim",
            "yonelme",
            "Verilen birleşik isme yönelme hâli eki getir.",
        ),
    ],
)
def test_instruction_supports_contextual_cases(category, task, expected_instruction):
    question = MorphologyQuestion(
        source_id="test:contextual-case",
        category=category,
        task=task,
        stem="örnek",
        choices=("birinci", "ikinci", "üçüncü"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == expected_instruction


@pytest.mark.parametrize(
    ("category", "task", "expected_instruction"),
    [
        (
            "fiil_cekimi",
            "genis",
            "Verilen fiili geniş zamanda, olumlu, birinci tekil kişide çekimle.",
        ),
        (
            "fiil_cekimi",
            "olumsuz_genis",
            "Verilen fiili geniş zamanda, olumsuz, birinci tekil kişide çekimle.",
        ),
        (
            "cati",
            "edilgen",
            "Verilen fiil gövdesini edilgen çatıya dönüştür. Zaman veya kişi eki ekleme.",
        ),
        (
            "cati",
            "ettirgen",
            "Verilen fiil gövdesini ettirgen çatıya dönüştür. Zaman veya kişi eki ekleme.",
        ),
    ],
)
def test_instruction_supports_verb_tasks(category, task, expected_instruction):
    question = MorphologyQuestion(
        source_id="test:verb-task",
        category=category,
        task=task,
        stem="yaz",
        choices=("yazarım", "yazmam", "yazdır"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == expected_instruction


@pytest.mark.parametrize(
    ("task", "suffix"),
    [
        ("lik", "-lık"),
        ("ci", "-cı"),
        ("li", "-lı"),
        ("siz", "-sız"),
        ("sal", "-sal"),
        ("les", "-laş"),
        ("le", "-la"),
    ],
)
def test_instruction_supports_derivational_suffixes(task, suffix):
    question = MorphologyQuestion(
        source_id="test:derivation",
        category="yapim_eki",
        task=task,
        stem="kitap",
        choices=("kitaplık", "kitablık", "kitaplik"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == (
        f"Verilen ada {suffix} yapım ekinin uygun biçimini getir."
    )


@pytest.mark.parametrize(
    ("task", "expected_steps"),
    [
        ("derinlik_1", "çokluk eki"),
        ("derinlik_2", "çokluk eki, birinci çoğul kişi iyelik eki"),
        (
            "derinlik_3",
            "çokluk eki, birinci çoğul kişi iyelik eki, bulunma hâli eki",
        ),
        (
            "derinlik_4",
            "çokluk eki, birinci çoğul kişi iyelik eki, bulunma hâli eki, -ki ilgi eki",
        ),
        (
            "derinlik_5",
            (
                "çokluk eki, birinci çoğul kişi iyelik eki, bulunma hâli eki, "
                "-ki ilgi eki, tekrar çokluk eki"
            ),
        ),
        (
            "derinlik_6",
            (
                "çokluk eki, birinci çoğul kişi iyelik eki, bulunma hâli eki, "
                "-ki ilgi eki, tekrar çokluk eki, ayrılma hâli eki"
            ),
        ),
        (
            "derinlik_7",
            (
                "çokluk eki, birinci çoğul kişi iyelik eki, bulunma hâli eki, "
                "-ki ilgi eki, tekrar çokluk eki, ayrılma hâli eki, rivayet eki"
            ),
        ),
        (
            "derinlik_8",
            (
                "çokluk eki, birinci çoğul kişi iyelik eki, bulunma hâli eki, "
                "-ki ilgi eki, tekrar çokluk eki, ayrılma hâli eki, rivayet eki, "
                "ikinci çoğul kişi eki"
            ),
        ),
    ],
)
def test_instruction_preserves_chain_order(task, expected_steps):
    question = MorphologyQuestion(
        source_id="test:chain",
        category="ek_zinciri",
        task=task,
        stem="ev",
        choices=("birinci", "ikinci", "üçüncü"),
        correct_index=0,
        is_real=True,
    )

    assert get_morphology_instruction(question) == (
        f"Verilen gövdeye sırasıyla {expected_steps} getir."
    )
