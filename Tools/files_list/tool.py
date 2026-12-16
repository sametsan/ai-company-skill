from pathlib import Path
import os

def run(dosya_yolu: str) -> str:
    """Dizini listeler."""
    try : 
        dir = os.listdir(dosya_yolu)
        if not dir:
            return "Dosya boş"
        else :
            return f"Dosyalar ".join(f"-{entry}" for entry in dir)
    except Exception as e:
        return f"{dosya_yolu} : Dizin listeleme hatası"

