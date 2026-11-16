from pathlib import Path

import httpx


def main() -> None:
    revision = "8584b14a829d5cc803bc227f44e9012e36e8ad04"
    url = (
        "https://huggingface.co/ecloudtech/Erk-14B"
        f"/resolve/{revision}/chat_template.jinja"
    )

    response = httpx.get(url, follow_redirects=True, timeout=30.0)
    response.raise_for_status()
    original = response.text

    faulty_text = "\\Erk-14B\\"

    if faulty_text not in original:
        raise ValueError("Beklenen şablon hatası bulunamadı.")

    corrected = original.replace(faulty_text, "Erk-14B")

    folder = Path(__file__).resolve().parents[1] / "templates"
    folder.mkdir(exist_ok=True)

    (folder / "erk14b-original.jinja").write_text(original, encoding="utf-8")
    (folder / "erk14b-fixed.jinja").write_text(corrected, encoding="utf-8")

    print("Kaynak sürümü:", revision)
    print("Düzeltilen ifade sayısı:", original.count(faulty_text))
    print("Şablon klasörü:", folder)


if __name__ == "__main__":
    main()
