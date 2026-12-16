import importlib.util
import json
from pathlib import Path
import ollama


MODEL_ADI = "qwen3.5:9b"
BASE_DIR = Path(__file__).resolve().parent
DEPARTMAN_DIR = BASE_DIR / "departmanlar"
TOOLS_DIR = BASE_DIR / "Tools"

# Her departmanın kendi kural dosyası ve yetkili olduğu tool listesi
DEPARTMAN_YETKILERI = {
    "Yazilim": ["web_read", "pdf_read", "pdf_write"],
    "Donanim": ["web_read", "pdf_read", "pdf_write"],
    "Muhasebe": ["pdf_read", "pdf_write"],
    "Pazarlama": ["web_read", "pdf_write"],
}


def toollari_yukle(tools_dir: Path) -> tuple[dict[str, dict], dict[str, callable]]:
    """Tools/<isim>/ altında schema.json ve tool.py (run fonksiyonu) yükler."""
    semalar: dict[str, dict] = {}
    fonksiyonlar: dict[str, callable] = {}

    if not tools_dir.exists():
        return semalar, fonksiyonlar

    for alt_klasor in sorted(tools_dir.iterdir()):
        if not alt_klasor.is_dir():
            continue

        schema_path = alt_klasor / "schema.json"
        tool_path = alt_klasor / "tool.py"

        if not (schema_path.exists() and tool_path.exists()):
            continue

        try:
            sema = json.loads(schema_path.read_text(encoding="utf-8"))
            tool_adi = sema.get("function", {}).get("name") or alt_klasor.name

            spec = importlib.util.spec_from_file_location(f"tool_{tool_adi}", tool_path)
            if spec and spec.loader:
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                if hasattr(modul, "run") and callable(modul.run):
                    semalar[tool_adi] = sema
                    fonksiyonlar[tool_adi] = modul.run
        except Exception as e:
            print(f"[Uyarı] '{alt_klasor.name}' tool yüklenemedi: {e}")

    return semalar, fonksiyonlar


def departman_kurallarini_oku(departman_adi: str) -> str:
    """İlgili departman klasöründeki .md veya .txt kural/not dosyalarını okur."""
    klasor = DEPARTMAN_DIR / departman_adi
    if not klasor.exists():
        return "Bu departman için özel kural dosyası bulunmuyor."

    parcalar: list[str] = []
    for dosya in sorted(klasor.iterdir()):
        if dosya.is_file() and dosya.suffix.lower() in {".md", ".txt"}:
            icerik = dosya.read_text(encoding="utf-8", errors="replace").strip()
            if icerik:
                parcalar.append(f"[{dosya.name}]\n{icerik[:1500]}")

    return "\n\n".join(parcalar) if parcalar else "Kural dosyası boş."


def ajan_döngüsü(
    sistem_promptu: str,
    gorev: str,
    semalar: list[dict] | None = None,
    fonksiyonlar: dict[str, callable] | None = None,
    max_adim: int = 5,
) -> str:
    """Tek bir ajan rolünü araç çağrılarıyla birlikte çalıştırır."""
    mesajlar = [
        {"role": "system", "content": sistem_promptu},
        {"role": "user", "content": gorev},
    ]
    fonksiyonlar = fonksiyonlar or {}

    for _ in range(max_adim):
        kwargs = {"model": MODEL_ADI, "messages": mesajlar}
        if semalar:
            kwargs["tools"] = semalar

        yanit = ollama.chat(**kwargs)
        msg = yanit.get("message", {})
        mesajlar.append(msg)

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return (msg.get("content") or "").strip()

        for cagri in tool_calls:
            fn = cagri.get("function", {})
            ad = fn.get("name", "")
            ham_arg = fn.get("arguments", {})

            if isinstance(ham_arg, str):
                try:
                    argumanlar = json.loads(ham_arg)
                except json.JSONDecodeError:
                    argumanlar = {}
            else:
                argumanlar = ham_arg or {}

            calistirilacak = fonksiyonlar.get(ad)
            if calistirilacak is None:
                sonuc = f"Hata: '{ad}' aracına bu departman yetkili değil veya araç yok."
            else:
                try:
                    sonuc = calistirilacak(**argumanlar)
                except Exception as e:
                    sonuc = f"Araç çalışırken hata oluştu ({ad}): {e}"

            mesajlar.append({
                "role": "tool",
                "name": ad,
                "content": str(sonuc),
            })

    return "Maksimum adım sınırına ulaşıldı; işlem tamamlanamadı."


def ceo_yonlendir(istek: str, departmanlar: list[str]) -> str:
    """Gelen işi en uygun departmana devreder."""
    sistem = (
        "Sen bir şirketin CEO'susun. Kullanıcının isteğini analiz et ve işi devredeceğin "
        f"tek departmanı seç. Geçerli departmanlar: {', '.join(departmanlar)}. "
        "Sadece departman adını yaz, başka hiçbir şey yazma."
    )
    secim = ajan_döngüsü(sistem_promptu=sistem, gorev=istek, max_adim=1).strip()
    for dept in departmanlar:
        if dept.lower() in secim.lower():
            return dept
    return departmanlar[0] if departmanlar else "Yazilim"


def departman_ajanini_calistir(
    departman_adi: str,
    gorev: str,
    tum_semalar: dict[str, dict],
    tum_fonksiyonlar: dict[str, callable],
) -> str:
    """Seçilen departmanın kuralları ve yetkili araçlarıyla görevi yürütür."""
    kurallar = departman_kurallarini_oku(departman_adi)
    yetkili_toollar = DEPARTMAN_YETKILERI.get(departman_adi, list(tum_fonksiyonlar.keys()))

    secili_semalar = [tum_semalar[t] for t in yetkili_toollar if t in tum_semalar]
    secili_fonksiyonlar = {t: tum_fonksiyonlar[t] for t in yetkili_toollar if t in tum_fonksiyonlar}

    sistem = (
        f"Sen şirketin '{departman_adi}' departmanında görevli uzman bir ajansın.\n"
        f"Departman kuralları ve notları:\n{kurallar}\n\n"
        f"Çalışma alanın: departmanlar/{departman_adi}/ (çıktı dosyaları gerekirse bu klasör altında veya belirtilen yolda oluştur).\n"
        f"Kullanabileceğin araçlar: {', '.join(secili_fonksiyonlar.keys()) or 'Yok'}.\n"
        "Bir işlem için uygun aracın varsa mutlaka o aracı çağır. Olmayan araç uydurma."
    )

    return ajan_döngüsü(
        sistem_promptu=sistem,
        gorev=gorev,
        semalar=secili_semalar,
        fonksiyonlar=secili_fonksiyonlar,
    )


def sirketi_baslat() -> None:
    tum_semalar, tum_fonksiyonlar = toollari_yukle(TOOLS_DIR)
    departmanlar = [
        d.name for d in sorted(DEPARTMAN_DIR.iterdir()) if d.is_dir()
    ] if DEPARTMAN_DIR.exists() else list(DEPARTMAN_YETKILERI.keys())

    print("Ajan Şirketi hazır.")
    print("Departmanlar:", departmanlar)
    print("Yüklü Araçlar:", list(tum_fonksiyonlar.keys()))
    print("-" * 50)

    while True:
        istek = input("\nGörev / İstek (çıkmak için 'q'): ").strip()
        if not istek or istek.lower() == "q":
            break

        hedef_dept = ceo_yonlendir(istek, departmanlar)
        print(f"[CEO] Görev '{hedef_dept}' departmanına devredildi...")

        cikti = departman_ajanini_calistir(hedef_dept, istek, tum_semalar, tum_fonksiyonlar)
        print(f"\n--- {hedef_dept} Yanıtı ---\n{cikti}")


if __name__ == "__main__":
    sirketi_baslat()