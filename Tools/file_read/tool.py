from pathlib import Path
import os

def run(dosya_yolu: str) -> str:
    """Dosyayı okur"""
    try : 
        file = open(dosya_yolu)
        if not file:
            return "Dosya yok"
        else :
            return file.read()
    except Exception as e:
        return f"{dosya_yolu} : Dosya okuma hatası"

