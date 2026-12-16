from pathlib import Path
from pypdf import PdfReader

class Department:
    """Departman klasörlerini ve içindeki dosyaları yöneten sınıf."""

    def __init__(self, base_dir: str = ".", rule_extensions: tuple[str, ...] = (".txt", ".md")):
        self.base_dir = Path(base_dir)
        self.rule_extensions = rule_extensions
        self.departments: list[str] = self.load_departments()

    def pdf_read(self,path):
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
        

    def load_departments(self) -> list[str]:
        """Ana dizindeki alt klasör isimlerini liste (array) olarak döndürür."""
        if not self.base_dir.exists() or not self.base_dir.is_dir():
            return []
        self.departments = [
            item.name for item in self.base_dir.iterdir() if item.is_dir()
        ]
        return self.departments

    def get_department_path(self, dept_name: str) -> Path:
        """Departman adına göre klasör yolunu döndürür."""
        return self.base_dir / dept_name

    def list_files(self, dept_name: str) -> list[str]:
        """Belirtilen departman klasöründeki dosya isimlerini listeler."""
        dept_path = self.get_department_path(dept_name)
        if not dept_path.exists() or not dept_path.is_dir():
            return []
        return [item.name for item in dept_path.iterdir() if item.is_file()]

    def read_department_rules(self, dept_name: str) -> str:
        """Departman klasöründeki kural dosyalarını okuyup birleştirir."""
        dept_path = self.get_department_path(dept_name)
        if not dept_path.exists() or not dept_path.is_dir():
            return f"'{dept_name}' departman klasörü bulunamadı."

        parts: list[str] = []
        for file_path in sorted(dept_path.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in self.rule_extensions:
                content = file_path.read_text(encoding="utf-8", errors="replace").strip()
                parts.append(f"[{file_path.name}]\n{content}")
            if file_path.suffix.lower()  in [".pdf"] :
                data = self.pdf_read(file_path)
                parts.append(data)

        return "\n\n".join(parts) if parts else "Bu departmanda kural dosyası bulunamadı."

    def merge_all_rules(self) -> str:
        """Tüm departmanların özel kurallarını tek metinde birleştirir."""
        self.load_departments()
        merged: list[str] = []

        for dep in self.departments:
            dep_rule = self.read_department_rules(dep)
            merged.append(f"=== {dep.upper()} DEPARTMANI ÖZEL KURALLARI ===\n{dep_rule}")

        return "\n\n".join(merged) if merged else "Hiç departman bulunamadı."