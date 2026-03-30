from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
import json
import asyncio
import shutil
from typing import List, Dict
from dotenv import load_dotenv, set_key
import fitz
from groq import Groq
from fastapi.responses import FileResponse
import requests
import re
from typing import List, Dict, Any, Optional
import openai

import sys

# Localização absoluta do .env para evitar erros de path no Windows
if getattr(sys, 'frozen', False):
    # Se rodando como executável (.exe)
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # Se rodando como script (.py)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH, override=True)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

# Estado Global do Servidor
class AppState:
    def __init__(self):
        self.is_running: bool = False
        self.processing_queue: List[str] = []
        self.processed_files: List[Dict[str, Any]] = []
        self.current_file: Dict[str, Any] = {} 
        self.needs_review: List[Dict[str, Any]] = [] 
        self.bypass_list: List[str] = [] 
        self.stats: Dict[str, int] = {"total": 0, "completed": 0, "failed": 0}

state = AppState()

# Modelos
class ConfigUpdate(BaseModel):
    prompt: str = None
    groq_key: str = None
    clickup_token: str = None
    list_id: str = None
    parent_id: str = None
    clickup_tags: str = None
    clickup_link: str = None
    clickup_description: str = None
    target_vehicle: str = None
    year_range: str = None
    enable_filter: str = None 
    enable_ai: str = None
    ai_provider: str = None
    openai_key: str = None
    gemini_key: str = None
    ai_model: str = None
    ai_temperature: float = None
    source_dir: str = None
    processed_dir: str = None
    revisar_dir: str = None
    chassi_dir: str = None

class ActionRequest(BaseModel):
    file_name: str
    action: str

# Funo central de configurao (Refresh em tempo real)
def get_config():
    load_dotenv(ENV_PATH, override=True)
    return {
        "CLICKUP_TOKEN": os.getenv("CLICKUP_TOKEN"),
        "LIST_ID": os.getenv("CLICKUP_LIST_ID"),
        "PARENT_ID": os.getenv("CLICKUP_PARENT_TASK_ID"),
        "CLICKUP_TAGS": os.getenv("CLICKUP_TAGS", ""),
        "CLICKUP_LINK": os.getenv("CLICKUP_LINK", ""),
        "CLICKUP_DESCRIPTION": os.getenv("CLICKUP_DESCRIPTION", "Processado via Schiavo Dashboard."),
        "SOURCE_DIR": os.getenv("SOURCE_DIR"),
        "REVISAR_DIR": os.getenv("REVISAR_DIR", r"C:\teste_n8n\Revisar"),
        "PROCESSED_DIR": os.getenv("PROCESSED_DIR", r"C:\teste_n8n\Processados"),
        "CHASSI_DIR": os.getenv("CHASSI_DIR", r"C:\teste_n8n\Lista de chassi"),
        "GROQ_API_KEY": os.getenv("GROQ_API_KEY"),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
        "GEMINI_API_KEY": os.getenv("GEMINI_API_KEY"),
        "TARGET_VEHICLE": os.getenv("TARGET_VEHICLE", "Chevrolet Onix"),
        "YEAR_RANGE": os.getenv("YEAR_RANGE", "2020-2026"),
        "ENABLE_FILTER": os.getenv("ENABLE_FILTER", "true"),
        "ENABLE_AI": os.getenv("ENABLE_AI", "true"),
        "AI_PROVIDER": os.getenv("AI_PROVIDER", "groq"),
        "AI_MODEL": os.getenv("AI_MODEL", "llama-3.3-70b-versatile"),
        "AI_TEMPERATURE": float(os.getenv("AI_TEMPERATURE", "0.1"))
    }

def call_ai(raw_text: str, config: dict, prompt: str) -> str:
    provider = config.get("AI_PROVIDER", "groq").lower()
    try:
        if provider == "openai":
            client = openai.OpenAI(api_key=config["OPENAI_API_KEY"])
            completion = client.chat.completions.create(
                model=config["AI_MODEL"],
                messages=[{"role": "system", "content": prompt}, {"role": "user", "content": raw_text}],
                temperature=config["AI_TEMPERATURE"],
                response_format={"type": "json_object"}
            )
            return str(json.loads(completion.choices[0].message.content).get("markdownContent", ""))
        elif provider == "gemini":
            import requests # Certificando o uso do resquests
            # Documentao da API Gemini REST: models/generateContent
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{config['AI_MODEL']}:generateContent?key={config['GEMINI_API_KEY']}"
            headers = {'Content-Type': 'application/json'}
            # Prepara o payload no formato Gemini, com System Instruction em formato estruturado
            payload = {
                "systemInstruction": {
                    "parts": [{"text": prompt}]
                },
                "contents": [{
                    "parts": [{"text": raw_text}]
                }],
                "generationConfig": {
                    "temperature": config.get("AI_TEMPERATURE", 0.1),
                    "responseMimeType": "application/json"
                }
            }
            res = requests.post(url, headers=headers, json=payload)
            if res.status_code != 200:
                raise Exception(f"Gemini API Error: {res.text}")
            
            res_json = res.json()
            if "candidates" in res_json and len(res_json["candidates"]) > 0:
                response_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                return str(json.loads(response_text).get("markdownContent", ""))
            else:
                raise Exception("Sem resposta gerada pelo Gemini.")
        else:
            client = Groq(api_key=config["GROQ_API_KEY"])
            completion = client.chat.completions.create(
                model=config["AI_MODEL"],
                messages=[{"role": "system", "content": prompt}, {"role": "user", "content": raw_text}],
                temperature=config["AI_TEMPERATURE"],
                response_format={"type": "json_object"}
            )
            return str(json.loads(completion.choices[0].message.content).get("markdownContent", ""))
    except Exception as e:
        return f"Erro na IA: {str(e)}\n\nTexto original:\n{raw_text[:500]}..."

def check_vehicle_compatibility(text, target, year_range_str):
    import unicodedata
    def normalize(t):
        if not t: return ""
        t = t.lower()
        t = unicodedata.normalize("NFD", t)
        t = re.sub(r'[\u0300-\u036f]', '', t)
        return t
        
    text_norm = normalize(text)
    target_norm = normalize(target)
    
    try:
        start_year, end_year = map(int, year_range_str.split('-'))
    except:
        start_year, end_year = 0, 9999
        
    years_found = [int(y) for y in re.findall(r'\b(19[5-9]\d|20[0-9]\d)\b', text)]
    year_is_invalid = False
    if years_found:
        if not any(start_year <= y <= end_year for y in years_found):
            year_is_invalid = True
            
    outros = ['renegade', 'compass', 'ram', 'argo', 'uno', 'palio', 'strada', 'hilux', 
              'corolla', 'hb20', 'onix', 'toro', 'gol', 'polo', 'civic', 'tracker', 
              'creta', 'nivus', 'saveiro', 'sw4', 'cruze', 's10', 'ranger', 'amarok', 
              'mobi', 'fastback', 'pulse', 'ka', 'fiesta', 'ecosport', 'fit', 'city', 
              'hrv', 'wrv', 'kicks', 'versa', 'march', 'sandero', 'logan', 'duster', 
              'kwid', 'celta', 'prisma', 'cobalt', 'spin', 'fox', 'voyage', 'virtus', 
              'tcrosso', 'taos', 'tiguan', 'jetta', 'golf', 'up', 'yaris', 'cronos', 'fiesta']
    
    target_parts = target_norm.split()
    target_model = target_parts[-1] if target_parts else target_norm
    
    mentions_target = bool(re.search(r'\b' + re.escape(target_norm) + r'\b', text_norm)) or \
                      bool(re.search(r'\b' + re.escape(target_model) + r'\b', text_norm))
    
    mentions_other = False
    for m in outros:
        m_norm = normalize(m)
        if m_norm != target_model and m_norm not in target_norm.split():
            if re.search(r'\b' + re.escape(m_norm) + r'\b', text_norm):
                mentions_other = True
                break
    
    if year_is_invalid:
        return False, f"Ano fora da faixa {year_range_str}"
    if mentions_target:
        return True, ""
    if mentions_other:
        return False, f"Outro veculo detectado"
    return True, ""

def process_file_task(file_path):
    # Recarrega config toda vez
    config = get_config()
    file_name = os.path.basename(file_path)
    state.current_file = {"name": file_name, "stage": "Extraindo Texto", "progress": 10}
    
    try:
        os.makedirs(config["PROCESSED_DIR"], exist_ok=True)
        os.makedirs(config["REVISAR_DIR"], exist_ok=True)
        if config["CHASSI_DIR"]: os.makedirs(config["CHASSI_DIR"], exist_ok=True)

        if not file_name.lower().endswith('.pdf'):
            state.needs_review.append({"name": file_name, "reason": "Formato invlido"})
            return

        with fitz.open(file_path) as doc:
            if doc.page_count == 0:
                state.needs_review.append({"name": file_name, "reason": "PDF vazio"})
                return
            if doc.page_count > 100:
                shutil.move(file_path, os.path.join(config["CHASSI_DIR"], file_name))
                state.stats["completed"] += 1
                return
            raw_text = "".join([page.get_text() for page in doc])
            
        chassis = re.findall(r'\b[A-HJ-NPR-Z0-9]{17}\b', raw_text)
        if len(chassis) > 5:
            shutil.move(file_path, os.path.join(config["CHASSI_DIR"], file_name))
            state.stats["completed"] += 1
            return
        
        enable_filter = str(config.get("ENABLE_FILTER", "true")).lower() == "true"
        is_bypassed = False
        
        if enable_filter and file_name not in state.bypass_list:
            state.current_file["stage"] = "Filtro Veculo"
            is_compat, reason = check_vehicle_compatibility(raw_text, config["TARGET_VEHICLE"], config["YEAR_RANGE"])
            if not is_compat:
                is_bypassed = True # Auto-tag as requested
        elif file_name in state.bypass_list:
            state.bypass_list.remove(file_name)
            is_bypassed = True

        enable_ai = str(config.get("ENABLE_AI", "true")).lower() == "true"
        md_content = ""

        if enable_ai:
            state.current_file["stage"] = "IA Processing"
            state.current_file["progress"] = 30
            with open("prompt_ia.txt", "r", encoding="utf-8") as f:
                prompt = f.read()
            md_content = call_ai(raw_text, config, prompt)
            
            state.current_file["stage"] = "Glossary"
            state.current_file["progress"] = 60
            if os.path.exists("glossary.json"):
                with open("glossary.json", "r", encoding="utf-8") as f:
                    glossary = json.load(f)
                for de, para in sorted(glossary, key=lambda x: len(x[0]), reverse=True):
                    md_content = re.compile(re.escape(de), re.IGNORECASE).sub(para, md_content)
        else:
            state.current_file["stage"] = "IA Desativada (Pulando)"
            state.current_file["progress"] = 60
            
        state.current_file["stage"] = "ClickUp Upload"
        state.current_file["progress"] = 80
        
        # PROPRIEDADE PARA O CORPO DO CARD (Apenas mensagem customizada)
        full_description = str(config.get("CLICKUP_DESCRIPTION", "Processado via Schiavo Dashboard."))

        task_url = f"https://api.clickup.com/api/v2/list/{config['LIST_ID']}/task"
        headers = {"Authorization": config["CLICKUP_TOKEN"], "Content-Type": "application/json"}
        payload = {
            "name": file_name,
            "description": full_description,
            "parent": config["PARENT_ID"]
        }
        
        tags = [t.strip() for t in config.get("CLICKUP_TAGS", "").split(",") if t.strip()]
        if is_bypassed: tags.append("Revisar")
        if tags: payload["tags"] = tags

        res = requests.post(task_url, headers=headers, json=payload)
        if res.status_code in [200, 201]:
            task_id = res.json().get("id")
            attach_url = f"https://api.clickup.com/api/v2/task/{task_id}/attachment"
            
            # PDF Original
            with open(file_path, "rb") as f:
                requests.post(attach_url, headers={"Authorization": config["CLICKUP_TOKEN"]}, files={"attachment": (file_name, f, "application/pdf")})
            
            # Texto IA (Como arquivo separado) - Anexa somente se IA foi usada e gerou texto
            txt_path = file_path.replace(".pdf", "_processado.txt")
            if enable_ai and md_content:
                txt_name = file_name.replace(".pdf", "_processado.txt")
                with open(txt_path, "w", encoding="utf-8") as f:
                    f.write(md_content)
                with open(txt_path, "rb") as f:
                    requests.post(attach_url, headers={"Authorization": config["CLICKUP_TOKEN"]}, files={"attachment": (txt_name, f, "text/plain")})
            
            # Link se houver
            if config.get("CLICKUP_LINK"):
                try: requests.post(attach_url, headers={"Authorization": config["CLICKUP_TOKEN"]}, params={"filename": "Link"}, data={"url": config["CLICKUP_LINK"]})
                except: pass
            
            shutil.move(file_path, os.path.join(config["PROCESSED_DIR"], file_name))
            if enable_ai and os.path.exists(txt_path):
                shutil.move(txt_path, os.path.join(config["PROCESSED_DIR"], os.path.basename(txt_path)))
        
        state.current_file["progress"] = 100
        state.stats["completed"] += 1
        state.processed_files.append({"name": file_name, "status": "Sucesso"})
    except Exception as e:
        state.stats["failed"] += 1
        state.processed_files.append({"name": file_name, "status": "Erro", "error": str(e)})
        state.needs_review.append({"name": file_name, "reason": str(e)})
    finally:
        state.current_file = {}

async def automation_loop():
    while state.is_running:
        config = get_config()
        if not config["SOURCE_DIR"] or not os.path.exists(config["SOURCE_DIR"]):
            await asyncio.sleep(5)
            continue
            
        all_files = os.listdir(config["SOURCE_DIR"])
        processed_names = [x["name"] for x in state.processed_files]
        review_names = [x["name"] for x in state.needs_review]
        files = [f for f in all_files if f not in processed_names and f not in review_names and f.lower().endswith('.pdf')]
        
        if not files:
            await asyncio.sleep(5)
            continue
            
        total_handled = state.stats["completed"] + state.stats["failed"] + len(state.needs_review)
        state.stats["total"] = len(files) + total_handled
        
        for f in files:
            if not state.is_running: break
            await asyncio.to_thread(process_file_task, os.path.join(config["SOURCE_DIR"], f))
        await asyncio.sleep(2)

@app.get("/")
async def read_index():
    return FileResponse("static/index.html")

@app.get("/api/state")
async def get_state():
    return {
        "is_running": state.is_running,
        "current_file": state.current_file if state.current_file.get("name") else None,
        "history": state.processed_files[-10:],
        "needs_review": state.needs_review,
        "stats": state.stats
    }

@app.post("/api/action")
async def handle_action(data: ActionRequest):
    config = get_config()
    file_path = os.path.join(config["SOURCE_DIR"], data.file_name)
    if data.action == "revisar":
        if os.path.exists(file_path):
            shutil.move(file_path, os.path.join(config["REVISAR_DIR"], data.file_name))
            state.stats["failed"] += 1
    elif data.action == "ignore":
        if data.file_name not in state.bypass_list: state.bypass_list.append(data.file_name)
    state.needs_review = [f for f in state.needs_review if f["name"] != data.file_name]
    return {"status": "ok"}

@app.post("/api/reset")
async def reset_state():
    state.processed_files = []; state.needs_review = []; state.bypass_list = []
    state.current_file = {}; state.stats = {"total": 0, "completed": 0, "failed": 0}
    state.is_running = False
    return {"status": "ok"}

@app.post("/api/control")
async def control_automation(command: str, background_tasks: BackgroundTasks):
    if command == "start":
        if not state.is_running:
            state.is_running = True
            background_tasks.add_task(automation_loop)
    elif command == "pause":
        state.is_running = False
    return {"status": "ok"}

@app.get("/api/config")
async def get_app_config():
    with open("prompt_ia.txt", "r", encoding="utf-8") as f: prompt = f.read()
    conf = get_config()
    return {
        "prompt": prompt, "groq_key": conf["GROQ_API_KEY"], "openai_key": conf.get("OPENAI_API_KEY", ""),
        "gemini_key": conf.get("GEMINI_API_KEY", ""),
        "clickup_token": conf["CLICKUP_TOKEN"], "list_id": conf["LIST_ID"], "parent_id": conf["PARENT_ID"],
        "clickup_tags": conf["CLICKUP_TAGS"], "clickup_link": conf["CLICKUP_LINK"],
        "clickup_description": conf["CLICKUP_DESCRIPTION"], "target_vehicle": conf["TARGET_VEHICLE"],
        "year_range": conf["YEAR_RANGE"], "enable_filter": conf["ENABLE_FILTER"], "enable_ai": conf.get("ENABLE_AI", "true"),
        "source_dir": conf["SOURCE_DIR"], "processed_dir": conf["PROCESSED_DIR"],
        "revisar_dir": conf["REVISAR_DIR"], "chassi_dir": conf["CHASSI_DIR"],
        "ai_provider": conf["AI_PROVIDER"], "ai_model": conf["AI_MODEL"], "ai_temperature": conf["AI_TEMPERATURE"]
    }

@app.post("/api/config")
async def update_config(data: ConfigUpdate):
    if data.prompt:
        with open("prompt_ia.txt", "w", encoding="utf-8") as f: f.write(data.prompt)
    env_vars = {
        "GROQ_API_KEY": data.groq_key, "OPENAI_API_KEY": data.openai_key, "GEMINI_API_KEY": data.gemini_key, "CLICKUP_TOKEN": data.clickup_token,
        "CLICKUP_LIST_ID": data.list_id, "CLICKUP_PARENT_TASK_ID": data.parent_id, "CLICKUP_TAGS": data.clickup_tags,
        "CLICKUP_LINK": data.clickup_link, "CLICKUP_DESCRIPTION": data.clickup_description,
        "TARGET_VEHICLE": data.target_vehicle, "YEAR_RANGE": data.year_range, "ENABLE_FILTER": data.enable_filter, "ENABLE_AI": data.enable_ai,
        "AI_PROVIDER": data.ai_provider, "AI_MODEL": data.ai_model, "AI_TEMPERATURE": str(data.ai_temperature) if data.ai_temperature is not None else None,
        "SOURCE_DIR": data.source_dir, "PROCESSED_DIR": data.processed_dir, "REVISAR_DIR": data.revisar_dir, "CHASSI_DIR": data.chassi_dir
    }
    for k, v in env_vars.items():
        if v is not None: set_key(ENV_PATH, k, str(v))
    load_dotenv(ENV_PATH, override=True)
    return {"status": "updated"}

@app.get("/api/glossary")
async def get_glossary():
    if not os.path.exists("glossary.json"): return []
    with open("glossary.json", "r", encoding="utf-8") as f: return json.load(f)

@app.post("/api/glossary")
async def update_glossary(data: List[List[str]]):
    with open("glossary.json", "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)
    return {"status": "updated"}

@app.post("/api/shutdown")
async def shutdown_server(background_tasks: BackgroundTasks):
    def terminate():
        import time
        time.sleep(1)
        os._exit(0)
    background_tasks.add_task(terminate)
    return {"status": "ok", "message": "Servidor encerrando..."}

if __name__ == "__main__":
    import uvicorn
    import sys
    
    # Fix para rodar uvicorn sem console (PyInstaller console=False)
    # Evita o erro 'NoneType' object has no attribute 'isatty'
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w')

    # Carrega a porta do arquivo .env ou usa 8000 como padrão
    load_dotenv(ENV_PATH, override=True)
    port = int(os.getenv("APP_PORT", 8000))
    
    # Adicionamos log_config=None para desativar os formatadores padro do uvicorn 
    # que tentam usar cores mesmo sem terminal
    uvicorn.run(app, host="0.0.0.0", port=port, log_config=None)
