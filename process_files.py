import os
import fitz  # PyMuPDF
from dotenv import load_dotenv
import requests
import json

from groq import Groq

load_dotenv()

# Configurações
CLICKUP_TOKEN = os.getenv("CLICKUP_TOKEN")
LIST_ID = os.getenv("CLICKUP_LIST_ID")
PARENT_ID = os.getenv("CLICKUP_PARENT_TASK_ID")
TARGET_VEHICLE = os.getenv("TARGET_VEHICLE")
SOURCE_DIR = os.getenv("SOURCE_DIR")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Inicializa clientes
client_groq = Groq(api_key=GROQ_API_KEY)

# Carrega Prompt e Glossário
def load_resources():
    with open("prompt_ia.txt", "r", encoding="utf-8") as f:
        prompt = f.read()
    with open("glossary.json", "r", encoding="utf-8") as f:
        glossary = json.load(f)
    return prompt, glossary

PROMPT_BASE, GLOSSARY = load_resources()

def process_with_ai(text):
    """Envia o texto para o Groq para organizar em Markdown."""
    try:
        completion = client_groq.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": PROMPT_BASE},
                {"role": "user", "content": text}
            ],
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        result = json.loads(completion.choices[0].message.content)
        return result.get("markdownContent", "")
    except Exception as e:
        print(f"Erro no processamento IA: {e}")
        return text

def apply_glossary(text):
    """Substitui termos técnicos com base no glossário."""
    # Ordena por tamanho da chave (decrescente) para evitar substituições parciais incorretas
    sorted_glossary = sorted(GLOSSARY, key=lambda x: len(x[0]), reverse=True)
    for de, para in sorted_glossary:
        # Substituição case-insensitive básica (pode ser melhorada com regex se necessário)
        import re
        pattern = re.compile(re.escape(de), re.IGNORECASE)
        text = pattern.sub(para, text)
    return text

def upload_clickup_attachment(task_id, file_path, content_type="application/pdf"):
    """Faz o upload de um arquivo como anexo de uma tarefa."""
    url = f"https://api.clickup.com/api/v2/task/{task_id}/attachment"
    headers = {
        "Authorization": CLICKUP_TOKEN
    }
    file_name = os.path.basename(file_path)
    try:
        with open(file_path, "rb") as f:
            files = {
                "attachment": (file_name, f, content_type)
            }
            response = requests.post(url, headers=headers, files=files)
            if response.status_code == 200 or response.status_code == 201:
                print(f"Arquivo anexado com sucesso: {file_name}")
            else:
                print(f"Erro ao anexar arquivo {file_name}: {response.text}")
    except Exception as e:
        print(f"Erro no upload do anexo {file_name}: {e}")

def create_clickup_subtask(name, description, original_pdf_path, processed_md_content):
    """Cria uma sub-tarefa, anexa o PDF original e o Markdown processado."""
    url = f"https://api.clickup.com/api/v2/list/{LIST_ID}/task"
    headers = {
        "Authorization": CLICKUP_TOKEN,
        "Content-Type": "application/json"
    }
    payload = {
        "name": name,
        "description": description,
        "parent": PARENT_ID
    }
    response = requests.post(url, headers=headers, json=payload)
    if response.status_code == 200 or response.status_code == 201:
        task_data = response.json()
        task_id = task_data.get("id")
        print(f"Tarefa criada: {name} (ID: {task_id})")
        
        # 1. Anexa PDF original
        upload_clickup_attachment(task_id, original_pdf_path)
        
        # 2. Cria arquivo MD temporário e anexa
        md_file_path = original_pdf_path.replace(".pdf", "_processado.md")
        with open(md_file_path, "w", encoding="utf-8") as f:
            f.write(processed_md_content)
        
        upload_clickup_attachment(task_id, md_file_path, content_type="text/markdown")
        
        # Remove arquivo MD temporário após upload (opcional)
        # os.remove(md_file_path)
    else:
        print(f"Erro ao criar tarefa: {response.text}")

def main():
    if not os.path.exists(SOURCE_DIR):
        print(f"Diretório não encontrado: {SOURCE_DIR}")
        return

    files = [f for f in os.listdir(SOURCE_DIR) if f.lower().endswith('.pdf')]
    print(f"Encontrados {len(files)} arquivos PDF.")

    for file_name in files:
        file_path = os.path.join(SOURCE_DIR, file_name)
        print(f"\n--- Iniciando processamento: {file_name} ---")
        
        try:
            # 1. Extração de texto
            doc = fitz.open(file_path)
            raw_text = ""
            for i, page in enumerate(doc):
                raw_text += page.get_text()
            
            # 2. Processamento IA (IA organiza e converte para Markdown)
            print("-> Chamando IA (Groq)...")
            md_content = process_with_ai(raw_text)
            
            # 3. Substituição pelo Glossário
            print("-> Aplicando substituições do glossário...")
            final_md_content = apply_glossary(md_content)
            
            # 4. Criação de Tarefa e Uploads
            # Agora usa a descrição personalizada do .env, seguindo a regra de manter o corpo limpo
            clickup_descr = os.getenv("CLICKUP_DESCRIPTION", "Processado via Schiavo Dashboard.")
            create_clickup_subtask(file_name, clickup_descr, file_path, final_md_content)
            
            print(f"--- Fim do processamento: {file_name} ---\n")
            
        except Exception as e:
            print(f"Erro crítico ao processar {file_name}: {e}")

if __name__ == "__main__":
    main()
