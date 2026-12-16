import ollama
from department import Department
from tools import Tools

MODEL_NAME = "qwen3.5:9b"
BASE_DIR = "Departmanlar/"  # Departman klasörlerinin bulunduğu dizin
MAX_STEPS = 5


def run_agent(user_prompt: str, dept_manager: Department, tools: Tools) -> str:
    
    system_rules = open("kurallar.md").read()
    merged_rules = dept_manager.merge_all_rules()

    system_prompt = (f"{system_rules} \n\n {merged_rules}" )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    tool_schemas = tools.get_schemas()

    for _ in range(MAX_STEPS):
        response = ollama.chat(
            model=MODEL_NAME,
            messages=messages,
            tools=tool_schemas,
            think=False
        )

        message = response["message"]
        messages.append(message)

        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            return message.get("content", "")

        for call in tool_calls:
            func_info = call.get("function", {})
            func_name = func_info.get("name", "")
            arguments = func_info.get("arguments") or {}

            tool_output = tools.execute(func_name, arguments)
            messages.append(
                {
                    "role": "tool",
                    "name": func_name,
                    "content": tool_output,
                }
            )

    return "Maksimum adım sınırına ulaşıldı; yanıt tamamlanamadı."


if __name__ == "__main__":
    dept_manager = Department(base_dir=BASE_DIR)
    tools = Tools(dept_manager)

    while 1:
        print("Bulunan departmanlar:", dept_manager.load_departments())

        soru = input("[----------------------] \n İsteğiniz? : ")
        cevap = run_agent(soru, dept_manager, tools)
        print("\n--- Agent Yanıtı ---")
        print(cevap)