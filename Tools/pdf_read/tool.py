from pathlib import Path
from pypdf import PdfReader


def run(dosya_yolu: str) -> str:
    """Yerel PDF dosyasından sayfa sayfa metin çıkarır."""
    path = Path(dosya_yolu.strip())

    if not path.exists() or not path.is_file():
        return f"Hata: '{path}' PDF dosyası bulunamadı."

    if path.suffix.lower() != ".pdf":
        return f"Hata: '{path.name}' geçerli bir .pdf dosyası değil."

    try:
        reader = PdfReader(str(path))
        sayfa_sayisi = len(reader.pages)
        parcalar: list[str] = []

        for idx, page in enumerate(reader.pages, start=1):
            metin = (page.extract_text() or "").strip()
            if metin:
                parcalar.append(f"--- Sayfa {idx}/{sayfa_sayisi} ---\n{metin}")

        if not parcalar:
            return (
                f"'{path.name}' dosyasında seçilebilir metin bulunamadı "
                "(PDF taranmış görsel/OCR gerektiren bir belge olabilir)."
            )

        cikti = f"Dosya: {path.name} (Toplam {sayfa_sayisi} sayfa)\n\n" + "\n\n".join(parcalar)
        return cikti[:]
    except Exception as e:
        return f"PDF okunurken hata oluştu: {e}"