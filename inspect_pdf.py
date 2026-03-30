import fitz
import os

SOURCE_DIR = r"C:\teste_n8n\entrada"
file_name = "Exemplo teste guiado2.pdf"
file_path = os.path.join(SOURCE_DIR, file_name)

try:
    doc = fitz.open(file_path)
    print(f"--- Conteúdo de {file_name} ---")
    for i, page in enumerate(doc):
        print(f"Página {i+1}:")
        print(page.get_text()[:1000]) # Primeiros 1000 caracteres
        print("-" * 20)
except Exception as e:
    print(f"Erro: {e}")
