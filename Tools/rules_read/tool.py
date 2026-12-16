
def run(department_name: str = "", department_manager=None) -> str:
    """Departman kurallarını döndürür."""
    if department_manager is None:
        return "Department yöneticisi bağlı değil."
    if department_name.strip():
        return department_manager.read_department_rules(department_name.strip())
    return department_manager.merge_all_rules()