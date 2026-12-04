import os
import json
import base64
import time
from github import Github, Auth
from google import genai
from google.genai import types
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# --- CONFIGURAÇÃO E CREDENCIAIS ---
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()

if not GITHUB_TOKEN or not GEMINI_API_KEY:
    raise ValueError("ERRO FATAL: GITHUB_TOKEN ou GEMINI_API_KEY não encontrados.")

# --- CLIENTES ---
auth = Auth.Token(GITHUB_TOKEN)
g = Github(auth=auth)

gemini_client = genai.Client(api_key=GEMINI_API_KEY)
print("🔍 Interrogando API do Google para listar modelos disponíveis (Apenas 1x)...")
available_models = [m.name for m in gemini_client.models.list()]
valid_models = [m for m in available_models if 'gemini-3' in m]
if not valid_models:
    valid_models = [m for m in available_models if 'gemini' in m]
    if not valid_models:
        raise RuntimeError("❌ Nenhum modelo de geração Gemini encontrado.")
GEMINI_MODEL_NAME = valid_models[-1].replace("models/", "")
print(f"🎯 Modelo Gemini padrão: {GEMINI_MODEL_NAME}")

if GROQ_API_KEY:
    groq_client = Groq(api_key=GROQ_API_KEY)
    GROQ_MODEL_NAME = "openai/gpt-oss-120b" 
    print(f"🛡️ Fallback Groq ativado: {GROQ_MODEL_NAME}")
else:
    groq_client = None
    print("⚠️ GROQ_API_KEY não encontrada. Fallback desativado.")

# --- CONSTANTES ---
ALLOWED_EXTENSIONS = ('.py', '.js', '.ts', '.go', '.json', '.yml', '.yaml', '.md', '.sql')
MAX_FILE_SIZE = 50 * 1024 

def get_repo_context(repo):
    """Varre o repositório truncando arquivos e o contexto total para não estourar APIs."""
    print(f"Buscando contexto de: {repo.name}...")
    context_str = f"Repositório: {repo.name}\n"
    
    try:
        contents = repo.get_contents("")
    except Exception:
        return context_str + "Repositório vazio ou sem permissão de leitura."

    total_chars = 0
    MAX_TOTAL_CHARS = 24000
    MAX_CHARS_PER_FILE = 1500

    while contents and total_chars < MAX_TOTAL_CHARS:
        file_content = contents.pop(0)
        
        if file_content.type == "dir":
            if file_content.name not in ["node_modules", "venv", ".venv", ".git", "dist", "build", "public", "assets"]:
                contents.extend(repo.get_contents(file_content.path))
        else:
            if file_content.name.endswith(ALLOWED_EXTENSIONS) and file_content.size < MAX_FILE_SIZE:
                try:
                    decoded = base64.b64decode(file_content.content).decode('utf-8')
                    
                    if len(decoded) > MAX_CHARS_PER_FILE:
                        decoded = decoded[:MAX_CHARS_PER_FILE] + "\n...[CÓDIGO TRUNCADO]"
                    
                    file_append = f"\n--- {file_content.path} ---\n{decoded}\n"
                    
                    if total_chars + len(file_append) > MAX_TOTAL_CHARS:
                        context_str += "\n...[CONTEXTO TOTAL TRUNCADO POR LIMITE DE TOKENS]"
                        break
                        
                    context_str += file_append
                    total_chars += len(file_append)
                except:
                    pass
                    
    return context_str

def generate_assets(context_str):
    """Gera README e About tentando Gemini primeiro. Se falhar, usa Groq."""
    prompt = f"""
    Act as a Senior Full Stack Software Engineer. Analyze the following project codebase.
    
    Codebase context:
    {context_str}
    
    Generate a highly professional technical portfolio documentation IN ENGLISH. 
    Focus on the architecture, tech stack, and the problem it solves. Do not use generic filler words.
    
    Return the response strictly in the following JSON format (no markdown code blocks around it):
    {{
        "about": "A concise, technical project description for the GitHub About section (max 100 characters).",
        "readme": "# Project Title\\n\\nComplete technical documentation in Markdown. Include: Overview, Tech Stack, Architecture/Features, and quick setup instructions."
    }}
    """

    try:
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        data = json.loads(response.text)
        return data.get("about"), data.get("readme")
        
    except Exception as e:
        print(f"⚠️ Falha no Gemini ({e}). Acionando fallback Groq...")
        
        if not groq_client:
            print("❌ Impossível usar fallback: GROQ_API_KEY ausente.")
            return None, None
            
        try:
            chat_completion = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=GROQ_MODEL_NAME,
                response_format={"type": "json_object"}
            )
            data = json.loads(chat_completion.choices[0].message.content)
            return data.get("about"), data.get("readme")
        except Exception as groq_e:
            print(f"❌ Erro crítico: Groq também falhou. ({groq_e})")
            return None, None

def process_repos():
    user = g.get_user()
    
    try:
        login = user.login
        print(f"✅ Autenticado no GitHub como: {login}")
    except Exception as e:
        raise RuntimeError(f"❌ Falha de Autenticação GitHub. Detalhe: {e}")

    # --- INTERATIVIDADE ---
    print("\nQuais repositórios você quer processar?")
    print("(Digite os nomes separados por vírgula ou aperte ENTER para processar todos)")
    target_input = input("Repositórios: ").strip()
    
    target_repos = [r.strip().lower() for r in target_input.split(',')] if target_input else []

    repos = user.get_repos(visibility="all")
    
    for repo in repos:
        if repo.fork:
            continue
            
        # Pula se o usuário especificou uma lista e o repo atual não está nela
        if target_repos and repo.name.lower() not in target_repos:
            continue
            
        print(f"\n🚀 Processando: {repo.full_name}")
        
        context_str = get_repo_context(repo)
        about_text, readme_text = generate_assets(context_str)
        
        if not about_text or not readme_text:
            print("⚠️ Falha ao gerar assets, pulando para o próximo.")
            continue
            
        # Atualiza o About
        try:
            repo.edit(description=about_text)
            print("✅ About atualizado.")
        except Exception as e:
            print(f"❌ Erro no About: {e}")
            
        # Comita o README.md
        try:
            readme = repo.get_contents("README.md")
            repo.update_file("README.md", "docs: update README via AI", readme_text, readme.sha)
            print("✅ README.md atualizado.")
        except:
            try:
                repo.create_file("README.md", "docs: create README via AI", readme_text)
                print("✅ README.md criado.")
            except Exception as e:
                print(f"❌ Erro no README: {e}")
                
        print("⏳ Aguardando 10 segundos para não estourar o Rate Limit...")
        time.sleep(10)

if __name__ == "__main__":
    process_repos()