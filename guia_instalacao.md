# Guia de Instalação em Novo Computador 🚀

Para rodar este aplicativo em outro computador, você precisará seguir estes 3 passos simples.

## 1. Instale o Python
Baixe e instale a versão mais recente do Python (3.10 ou superior) para Windows:
- **Site Oficial:** [python.org/downloads](https://www.python.org/downloads/)
- **IMPORTANTE:** Durante a instalação, marque a caixa **"Add Python to PATH"**.

## 2. Copie os Arquivos
Pegue a pasta completa `C:\Antigravity` do seu computador atual e cole no novo computador (recomenda-se manter o mesmo caminho `C:\Antigravity`).

## 3. Instale as Bibliotecas (Dependências)
Abra o **Terminal** (CMD ou PowerShell), entre na pasta do projeto e execute os comandos abaixo:

```powershell
# 1. Entrar na pasta do projeto
cd C:\Antigravity

# 2. Instalar as bibliotecas essenciais para o app
pip install fastapi uvicorn python-dotenv PyMuPDF groq openai requests pydantic
```

---

### Verificação de Configuração
Certifique-se de que os seguintes arquivos estão presentes na pasta:
- `main.py` (O coração do app)
- `static/` (A pasta com o visual do dashboard)
- `.env` (Suas chaves de API e configurações)
- `iniciar.bat` (O arquivo que você clica para abrir o app)

### Como Iniciar
Após instalar as bibliotecas, basta dar um duplo clique no arquivo `iniciar.bat` para rodar o sistema!
