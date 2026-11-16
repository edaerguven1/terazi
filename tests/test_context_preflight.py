import pytest

from experiments.baglam_kontrol import check_prompt


@pytest.mark.parametrize(("count", "fits"), [(1920, True), (1921, False)])
def test_context_reserves_output_and_includes_chat_template(count, fits):
    class Tokenizer:
        def apply_chat_template(self, messages, **kwargs):
            assert messages == [{"role": "user", "content": "Soru"}]
            assert kwargs == {
                "chat_template": "Şablon",
                "tokenize": True,
                "add_generation_prompt": True,
                "return_dict": False,
            }
            return [0] * count

    result = check_prompt(Tokenizer(), "Şablon", "Soru", 2048, 128)
    assert result == {
        "prompt_tokens": count,
        "required_tokens": count + 128,
        "fits": fits,
    }
