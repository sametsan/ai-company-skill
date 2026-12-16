from pathlib import Path
import requests


def run(url: str) -> str:
    """Verilen URL'deki web sayfasını veya dosyayı diske kaydeder."""
    try : 
        dosya_adi = Path("tmp/_cache.html")
        dosya_adi.parent.mkdir(parents=True, exist_ok=True)

        url = url.strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        r = requests.get(url, timeout=15)
        r.raise_for_status()

        dosya_adi.write_bytes(r.content)
        return dosya_adi.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return f"{url} : Adres okuma hatası"
