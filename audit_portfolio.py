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
        raise RuntimeError("❌ Nenhum modelo Gemini encontrado.")
GEMINI_MODEL_NAME = valid_models[-1].replace("models/", "")
print(f"🎯 Modelo Gemini: {GEMINI_MODEL_NAME}")

if GROQ_API_KEY:
    groq_client = Groq(api_key=GROQ_API_KEY)
    GROQ_MODEL_NAME = "openai/gpt-oss-120b" 
    print(f"🛡️ Fallback Groq ativado: {GROQ_MODEL_NAME}")
else:
    groq_client = None

def get_repo_summary(repo):
    """Lê APENAS o About e o README para economizar tokens massivamente."""
    print(f"Buscando README e About de: {repo.name}...")
    
    about_text = repo.description or "Sem descrição."
    readme_text = "Sem README."
    
    try:
        # Usa o método oficial do PyGithub para caçar o README independente da extensão
        readme_file = repo.get_readme()
        decoded = base64.b64decode(readme_file.content).decode('utf-8')
        
        # Limite de segurança de 10k chars só para READMEs monstruosos
        if len(decoded) > 10000:
            decoded = decoded[:10000] + "\n...[TRUNCADO]"
            
        readme_text = decoded
    except:
        pass
        
    return f"Repositório: {repo.name}\nAbout: {about_text}\n\n--- README ---\n{readme_text}"

def audit_repo(context_str, current_name):
    """Gera score, recomendação de visibilidade e nome PascalCase com base no README."""
    prompt = f"""
    Act as a Senior Portfolio Manager. Analyze this project based on its README and About. 
    Current name: {current_name}
    
    Context:
    {context_str}
    
    Tasks:
    1. Standardize the repository name to PascalCase (e.g., E2ECrypto, CustomerProspect). Remove spaces, hyphens, and underscores. Capitalize the first letter of each word.
    2. Evaluate if this belongs in a PUBLIC portfolio or should be PRIVATE (e.g., obsolete, testing, empty, or has sensitive hardcoded data).
    3. Give a portfolio score (0-100) based on complexity, completeness, and value.
    
    Return STRICTLY JSON:
    {{
        "suggested_name": "PascalCaseName",
        "visibility": "public", 
        "portfolio_score": 85
    }}
    """

    try:
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json")
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"⚠️ Falha no Gemini ({e}). Acionando fallback Groq...")
        if not groq_client: return None
        try:
            chat_completion = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=GROQ_MODEL_NAME,
                response_format={"type": "json_object"}
            )
            return json.loads(chat_completion.choices[0].message.content)
        except Exception as groq_e:
            print(f"❌ Erro Groq: {groq_e}")
            return None

def process_audit():
    user = g.get_user()
    try:
        print(f"✅ Autenticado no GitHub como: {user.login}")
    except Exception as e:
        raise RuntimeError(f"❌ Falha de Autenticação. Detalhe: {e}")

    # --- INTERATIVIDADE ---
    print("\nQuais repositórios você quer auditar?")
    print("(Digite os nomes separados por vírgula ou aperte ENTER para processar todos)")
    target_input = input("Repositórios: ").strip()
    
    target_repos = [r.strip().lower() for r in target_input.split(',')] if target_input else []

    repos = user.get_repos(visibility="all")
    ranking = []
    
    for repo in repos:
        if repo.fork:
            continue
            
        if target_repos and repo.name.lower() not in target_repos:
            continue
            
        print(f"\n🚀 Auditando: {repo.full_name}")
        context_str = get_repo_summary(repo)
        
        data = audit_repo(context_str, repo.name)
        if not data:
            continue
            
        new_name = data.get("suggested_name", repo.name)
        is_private = True if data.get("visibility", "").lower() == "private" else False
        score = data.get("portfolio_score", 0)
        
        ranking.append({
            "old_name": repo.name,
            "new_name": new_name,
            "score": score,
            "private": is_private
        })

        # Atualiza Nome e Visibilidade
        try:
            print(f"⚙️ Aplicando: Nome -> {new_name} | Visibilidade -> {'Privado' if is_private else 'Público'}")
            repo.edit(name=new_name, private=is_private)
            print("✅ Configurações atualizadas com sucesso.")
        except Exception as e:
            print(f"❌ Erro ao atualizar configurações (Pode ser conflito de nome): {e}")

        # Com menos tokens, o rate limit é menos agressivo, mas mantemos 5 seg por segurança
        print("⏳ Aguardando 5 segundos...")
        time.sleep(5)

    if not ranking:
        print("Nenhum repositório foi processado.")
        return

    # Gera o arquivo final de Ranking
    print("\n📊 Gerando PORTFOLIO_RANKING.md...")
    ranking.sort(key=lambda x: x["score"], reverse=True)
    
    with open("PORTFOLIO_RANKING.md", "w", encoding="utf-8") as f:
        f.write("# Sens Labs - Portfolio Ranking\n\n")
        f.write("| Rank | Score | Repositório | Status |\n")
        f.write("|---|---|---|---|\n")
        for idx, item in enumerate(ranking):
            status = "🔒 Privado" if item["private"] else "🌍 Público"
            f.write(f"| {idx + 1} | {item['score']}/100 | **{item['new_name']}** (era {item['old_name']}) | {status} |\n")
            
    print("🚀 Auditoria concluída. Abra o arquivo PORTFOLIO_RANKING.md.")

if __name__ == "__main__":
    process_audit()