from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def _register_unicode_font() -> tuple[str, str]:
    """Türkçe karakter destekleyen bir TTF font kaydeder ve (normal, bold) adını döndürür."""
    candidates = [
        ("ArialUni", "ArialUni-Bold", Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        ("DejaVuSans", "DejaVuSans-Bold", Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
    ]

    for reg_name, bold_name, reg_path, bold_path in candidates:
        if reg_path.exists():
            try:
                pdfmetrics.registerFont(TTFont(reg_name, str(reg_path)))
                if bold_path.exists():
                    pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
                    return reg_name, bold_name
                return reg_name, reg_name
            except Exception:
                continue

    return "Helvetica", "Helvetica-Bold"


def _wrap_lines(c: canvas.Canvas, text: str, font_name: str, font_size: int, max_width: float) -> list[str]:
    """Metni satır sonları ve genişliğe göre satırlara böler."""
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        words = paragraph.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip() if current else word
            if c.stringWidth(candidate, font_name, font_size) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                # Tek bir kelime bile max_width'ten uzunsa karakter bazlı böl
                if c.stringWidth(word, font_name, font_size) > max_width:
                    chunk = ""
                    for ch in word:
                        if c.stringWidth(chunk + ch, font_name, font_size) <= max_width:
                            chunk += ch
                        else:
                            if chunk:
                                lines.append(chunk)
                            chunk = ch
                    current = chunk
                else:
                    current = word
        lines.append(current)
    return lines


def run(dosya_yolu: str, icerik: str, baslik: str = "") -> str:
    """Verilen metni belirtilen PDF dosyasına yazar."""
    path = Path(dosya_yolu.strip())

    if path.suffix.lower() != ".pdf":
        path = path.with_suffix(".pdf")

    if not icerik.strip():
        return "Hata: PDF'e yazılacak 'icerik' boş olamaz."

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        font_regular, font_bold = _register_unicode_font()

        c = canvas.Canvas(str(path), pagesize=A4)
        width, height = A4
        margin_x = 2 * cm
        margin_y = 2 * cm
        usable_width = width - 2 * margin_x
        y = height - margin_y

        if baslik.strip():
            title_size = 15
            c.setFont(font_bold, title_size)
            for t_line in _wrap_lines(c, baslik.strip(), font_bold, title_size, usable_width):
                if y < margin_y + 24:
                    c.showPage()
                    y = height - margin_y
                    c.setFont(font_bold, title_size)
                c.drawString(margin_x, y, t_line)
                y -= 22
            y -= 8

        body_size = 11
        line_height = 16
        c.setFont(font_regular, body_size)

        for line in _wrap_lines(c, icerik, font_regular, body_size, usable_width):
            if y < margin_y:
                c.showPage()
                y = height - margin_y
                c.setFont(font_regular, body_size)
            c.drawString(margin_x, y, line)
            y -= line_height

        c.save()
        return f"PDF başarıyla oluşturuldu: '{path}'"
    except Exception as e:
        return f"PDF yazılırken hata oluştu: {e}"