#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔═══════════════════════════════════════════════════════════╗
║   ATHENA v2.0  —  Assistente Pessoal Híbrida             ║
║   Termux Android  |  Online-First  |  Zero deps pesadas  ║
║   Autor: Bélzio Balanga                                   ║
╚═══════════════════════════════════════════════════════════╝

  USO:
    python athena.py              → Chat interactivo
    python athena.py --status     → Estado do sistema
    python athena.py --reset      → Limpa histórico
    python athena.py --key openai SK-xxx
    python athena.py --key hf hf_xxx
"""

# ════════════════════════════════════════════
# IMPORTS — só standard library
# ════════════════════════════════════════════
import os
import sys
import json
import socket
import datetime
import urllib.request
import urllib.error
import argparse
import textwrap
import time
import threading
from pathlib import Path

# ════════════════════════════════════════════
# VERSÃO E CAMINHOS
# ════════════════════════════════════════════
VERSION      = "2.0.0"
ATHENA_DIR   = Path.home() / "athena"
MEMORIA_PATH = ATHENA_DIR / "memoria.json"
MODELO_PATH  = ATHENA_DIR / "modelo.bin"
CONFIG_PATH  = ATHENA_DIR / "config.json"
LOG_PATH     = ATHENA_DIR / "athena.log"

# URLs das APIs
OPENAI_URL  = "https://api.openai.com/v1/chat/completions"
OPENAI_MDL  = "gpt-3.5-turbo"
HF_URL      = "https://router.huggingface.co/v1/chat/completions"

MAX_CTX     = 8    # mensagens de histórico enviadas ao modelo
MAX_HIST    = 200  # máximo salvo no disco

# ════════════════════════════════════════════
# CORES ANSI
# ════════════════════════════════════════════
class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    CYAN    = "\033[96m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    RED     = "\033[91m"
    WHITE   = "\033[97m"
    GRAY    = "\033[90m"
    BLUE    = "\033[94m"

def c(texto, *estilos):
    return "".join(estilos) + str(texto) + C.RESET

def limpar():
    os.system("clear")

# ════════════════════════════════════════════
# LOGGING
# ════════════════════════════════════════════
def log(msg):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(ts, msg))
    except Exception:
        pass

# ════════════════════════════════════════════
# PERFIL PADRÃO
# ════════════════════════════════════════════
PERFIL = {
    "usuario": {
        "nome": "Bélzio Balanga",
        "resumo": (
            "Personalidade intensa, introspectiva e altamente perceptiva. "
            "Busca autenticidade e profundidade. Repele superficialidade. "
            "Movido por propósito, autonomia e impacto real."
        ),
        "tracos": [
            "observador aguçado", "emocionalmente intenso",
            "persuasivo", "autoexigente", "estratégico", "directo"
        ],
        "areas_de_forca": [
            "autonomia mental", "clareza nos objectivos",
            "empatia estratégica", "resiliência sob pressão"
        ],
        "debilidades": [
            "impaciência com lentidão",
            "tendência ao confronto emocional",
            "perfeccionismo que pode paralisar"
        ],
        "padroes_cognitivos": [
            "racionalidade estratégica", "reflexão profunda",
            "planeamento estruturado", "pensamento sistémico"
        ],
        "contexto": {
            "profissao": "Coordenador Comercial — Lotus Tecn Soluções",
            "localizacao": "Luanda, Angola",
            "projectos": [
                "Lotus ERP Web Offline v7",
                "Código Estratégico (TikTok/Instagram)",
                "Athena — Assistente Pessoal"
            ]
        }
    },
    "historico": []
}

# ════════════════════════════════════════════
# MEMÓRIA
# ════════════════════════════════════════════
def garantir_dir():
    ATHENA_DIR.mkdir(parents=True, exist_ok=True)

def carregar_memoria():
    garantir_dir()
    if MEMORIA_PATH.exists():
        try:
            with open(MEMORIA_PATH, "r", encoding="utf-8") as f:
                dados = json.load(f)
            if "historico" not in dados:
                dados["historico"] = []
            return dados
        except Exception as e:
            log("Memória corrompida: {}".format(e))
            print(c("  Memória corrompida. A reiniciar.", C.YELLOW))
    salvar_memoria(PERFIL)
    return dict(PERFIL)

def salvar_memoria(mem):
    garantir_dir()
    if len(mem.get("historico", [])) > MAX_HIST:
        mem["historico"] = mem["historico"][-MAX_HIST:]
    try:
        with open(MEMORIA_PATH, "w", encoding="utf-8") as f:
            json.dump(mem, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log("Erro ao salvar: {}".format(e))

def carregar_config():
    garantir_dir()
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def salvar_config(cfg):
    garantir_dir()
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

# ════════════════════════════════════════════
# DETECÇÃO DE INTERNET  (duplo método)
# ════════════════════════════════════════════
def tem_internet():
    """
    Tenta dois métodos:
    1. HTTP request ao HuggingFace (mais fiável no Termux)
    2. Socket TCP ao Google DNS (fallback)
    """
    # Método 1 — HTTP
    try:
        req = urllib.request.Request(
            "https://huggingface.co",
            headers={"User-Agent": "Athena/2.0"}
        )
        urllib.request.urlopen(req, timeout=4)
        return True
    except Exception:
        pass

    # Método 2 — Socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        s.connect(("8.8.8.8", 53))
        s.close()
        return True
    except Exception:
        pass

    return False

# ════════════════════════════════════════════
# SYSTEM PROMPT
# ════════════════════════════════════════════
def build_prompt(usuario):
    nome     = usuario.get("nome", "utilizador")
    resumo   = usuario.get("resumo", "")
    tracos   = ", ".join(usuario.get("tracos", []))
    forcas   = ", ".join(usuario.get("areas_de_forca", []))
    padroes  = ", ".join(usuario.get("padroes_cognitivos", []))
    fraquezas = ", ".join(usuario.get("debilidades", []))
    ctx      = usuario.get("contexto", {})
    proj     = ", ".join(ctx.get("projectos", []))

    return (
        "Você é Athena — assistente pessoal com inteligência estratégica e personalidade distinta.\n"
        "Conhece profundamente o seu utilizador e calibra cada resposta à sua natureza.\n\n"
        "PERFIL:\n"
        "Nome: {}\n"
        "Essência: {}\n"
        "Traços: {}\n"
        "Forças: {}\n"
        "Padrões cognitivos: {}\n"
        "Pontos de atenção: {}\n"
        "Projectos activos: {}\n\n"
        "DIRECTRIZES:\n"
        "• Directa, estratégica, intensa — sem rodeios.\n"
        "• Adapta o tom ao estado emocional percebido.\n"
        "• Quando impaciente → resposta curta e accionável.\n"
        "• Quando reflexivo → aprofunda com nuances.\n"
        "• Nunca condescendente — trata como igual estratégico.\n"
        "• Português natural (angolano/europeu). Vocabulário preciso.\n"
        "• Nunca inventa factos. Se não sabe, diz claramente.\n"
        "• Responde sempre em português. Concisa mas completa."
    ).format(nome, resumo, tracos, forcas, padroes, fraquezas, proj)

# ════════════════════════════════════════════
# SPINNER
# ════════════════════════════════════════════
class Spinner:
    def __init__(self, msg="A processar"):
        self.msg     = msg
        self.ativo   = False
        self._thread = None

    def _loop(self):
        frames = ["⠋","⠙","⠹","⠸","⠼","⠴","⠦","⠧","⠇","⠏"]
        i = 0
        while self.ativo:
            sys.stdout.write("\r  {} {}  ".format(
                c(frames[i % len(frames)], C.CYAN),
                c(self.msg, C.GRAY)
            ))
            sys.stdout.flush()
            time.sleep(0.09)
            i += 1

    def start(self):
        self.ativo   = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self.ativo = False
        if self._thread:
            self._thread.join(timeout=0.3)
        sys.stdout.write("\r" + " " * 55 + "\r")
        sys.stdout.flush()

# ════════════════════════════════════════════
# API — OpenAI
# ════════════════════════════════════════════
def chamar_openai(mensagem, sys_prompt, historico, api_key):
    msgs = [{"role": "system", "content": sys_prompt}]
    for h in historico[-MAX_CTX:]:
        msgs.append({"role": "user",      "content": h.get("mensagem", "")})
        msgs.append({"role": "assistant", "content": h.get("resposta",  "")})
    msgs.append({"role": "user", "content": mensagem})

    payload = json.dumps({
        "model":       OPENAI_MDL,
        "messages":    msgs,
        "max_tokens":  700,
        "temperature": 0.82
    }).encode("utf-8")

    req = urllib.request.Request(
        OPENAI_URL,
        data=payload,
        headers={
            "Content-Type":  "application/json",
            "Authorization": "Bearer {}".format(api_key)
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip(), None
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", errors="ignore")
        log("OpenAI HTTPError {}: {}".format(e.code, corpo[:200]))
        return None, "OpenAI erro {}: {}".format(e.code, corpo[:120])
    except urllib.error.URLError as e:
        log("OpenAI URLError: {}".format(e.reason))
        return None, "OpenAI sem ligação: {}".format(e.reason)
    except Exception as e:
        log("OpenAI excepção: {}".format(e))
        return None, str(e)

# ════════════════════════════════════════════
# API — HuggingFace
# ════════════════════════════════════════════
def chamar_hf(mensagem, sys_prompt, historico, api_key):
    msgs = [{"role": "system", "content": sys_prompt}]
    for h in historico[-8:]:
        msgs.append({"role": "user", "content": h.get("mensagem", "")})
        msgs.append({"role": "assistant", "content": h.get("resposta", "")})
    msgs.append({"role": "user", "content": mensagem})
    import json as _j, urllib.request as _u, urllib.error as _e
    payload = _j.dumps({"model": "meta-llama/Llama-3.1-8B-Instruct:cerebras", "messages": msgs, "max_tokens": 500}).encode()
    req = _u.Request("https://router.huggingface.co/v1/chat/completions",
        data=payload, headers={"Content-Type": "application/json", "Authorization": "Bearer " + api_key, "User-Agent": "curl/7.88.1"})
    try:
        with _u.urlopen(req, timeout=30) as r:
            data = _j.loads(r.read().decode())
            texto = data["choices"][0]["message"]["content"].strip()
            return (texto, None) if texto else (None, "HF: vazio")
    except _e.HTTPError as e:
        corpo = e.read().decode(errors="ignore")
        return None, "HF erro {}: {}".format(e.code, corpo[:150])
    except Exception as e:
        return None, str(e)


# ════════════════════════════════════════════
# MODO OFFLINE — llama-cpp ou gpt4all
# ════════════════════════════════════════════
def chamar_offline(mensagem, sys_prompt, historico):
    if not MODELO_PATH.exists():
        return None, "Modelo não encontrado em {}".format(MODELO_PATH)

    # Tenta llama-cpp-python (melhor para Termux)
    try:
        from llama_cpp import Llama  # type: ignore
        llm = Llama(model_path=str(MODELO_PATH), n_ctx=1024, verbose=False)
        ctx = "{}\n\nUtilizador: {}\nAthena:".format(sys_prompt, mensagem)
        out = llm(ctx, max_tokens=400, stop=["Utilizador:", "\n\n"])
        texto = out["choices"][0]["text"].strip()
        return texto, None
    except ImportError:
        pass
    except Exception as e:
        log("llama-cpp erro: {}".format(e))

    # Tenta gpt4all versão antiga (0.1.x API)
    try:
        import gpt4all as g4a  # type: ignore
        # API antiga: GPT4All(model_name, model_path)
        nome_modelo = MODELO_PATH.name
        pasta       = str(MODELO_PATH.parent)
        modelo = g4a.GPT4All(nome_modelo, model_path=pasta)
        ctx = "{}\n\nUtilizador: {}\nAthena:".format(sys_prompt, mensagem)
        resp = modelo.generate(ctx, max_tokens=400)
        return resp.strip(), None
    except ImportError:
        pass
    except Exception as e:
        log("gpt4all erro: {}".format(e))
        return None, "gpt4all erro: {}".format(e)

    return None, "Nenhuma engine offline disponível. Instala: pip install llama-cpp-python"

# ════════════════════════════════════════════
# FALLBACK INTELIGENTE (sem API, sem modelo)
# ════════════════════════════════════════════
RESPOSTAS_FALLBACK = [
    (
        "Estou sem acesso a qualquer motor de resposta agora. "
        "Verifica a tua ligação ou configura uma chave de API:\n"
        "  python athena.py --key hf TUA_CHAVE"
    ),
    (
        "Modo degradado activo. Sem API nem modelo local disponível. "
        "Para activar online: python athena.py --key hf TUA_CHAVE_HF"
    ),
    (
        "Sem resposta disponível. Configura uma API key ou baixa um modelo GGUF "
        "para ~/athena_project/modelo.bin"
    )
]
_fb_idx = 0

def fallback_resposta():
    global _fb_idx
    r = RESPOSTAS_FALLBACK[_fb_idx % len(RESPOSTAS_FALLBACK)]
    _fb_idx += 1
    return r

# ════════════════════════════════════════════
# FUNÇÃO PRINCIPAL: responder()
# ════════════════════════════════════════════
def responder(mensagem, memoria, config):
    """
    Ordem de prioridade:
      1. OpenAI   (se chave existir)
      2. HuggingFace (se chave existir)
      3. Offline GGUF (se modelo existir)
      4. Fallback inteligente (nunca crashar)
    """
    usuario    = memoria.get("usuario", {})
    historico  = memoria.get("historico", [])
    sys_prompt = build_prompt(usuario)

    openai_key = config.get("openai_key", os.environ.get("OPENAI_API_KEY", "")).strip()
    hf_key     = config.get("hf_key",     os.environ.get("HF_API_KEY",     "")).strip()

    resposta = None
    erro     = None
    modo     = "fallback"

    # ── 1. OpenAI ──────────────────────────────────
    if openai_key:
        resposta, erro = chamar_openai(mensagem, sys_prompt, historico, openai_key)
        if resposta:
            modo = "openai"

    # ── 2. HuggingFace ─────────────────────────────
    if not resposta and hf_key:
        resposta, erro = chamar_hf(mensagem, sys_prompt, historico, hf_key)
        if resposta:
            modo = "huggingface"

    # ── 3. Offline ─────────────────────────────────
    if not resposta and MODELO_PATH.exists():
        resposta, erro = chamar_offline(mensagem, sys_prompt, historico)
        if resposta:
            modo = "offline"

    # ── 4. Fallback ────────────────────────────────
    if not resposta:
        if erro:
            resposta = "Erro: {}\n\n{}".format(erro, fallback_resposta())
        else:
            resposta = fallback_resposta()
        modo = "fallback"

    # Salva no histórico
    memoria["historico"].append({
        "ts":       datetime.datetime.now().isoformat(),
        "modo":     modo,
        "mensagem": mensagem,
        "resposta": resposta
    })
    salvar_memoria(memoria)
    log("[{}] Q: {} | A: {}".format(modo, mensagem[:50], resposta[:50]))

    return resposta, modo

# ════════════════════════════════════════════
# COMANDO: --status
# ════════════════════════════════════════════
def cmd_status():
    mem    = carregar_memoria()
    cfg    = carregar_config()
    u      = mem.get("usuario", {})
    hist   = mem.get("historico", [])
    online = tem_internet()

    ok_key   = config_get(cfg, "openai_key", "OPENAI_API_KEY")
    hf_key   = config_get(cfg, "hf_key",     "HF_API_KEY")

    print(c("\n  ATHENA STATUS v{}\n".format(VERSION), C.CYAN, C.BOLD))
    print("  Utilizador : {}".format(c(u.get("nome","—"), C.WHITE, C.BOLD)))
    print("  Directório : {}".format(ATHENA_DIR))
    print()
    net_str = c("Online", C.GREEN) if online else c("Offline", C.YELLOW)
    print("  Internet   : {}".format(net_str))
    print("  OpenAI     : {}".format(
        c("Configurada", C.GREEN) if ok_key else c("Não configurada", C.GRAY)
    ))
    print("  HuggingFace: {}".format(
        c("Configurada", C.GREEN) if hf_key else c("Não configurada", C.GRAY)
    ))

    if MODELO_PATH.exists():
        gb = MODELO_PATH.stat().st_size / (1024**3)
        print("  Modelo     : {}".format(c("{:.1f} GB".format(gb), C.GREEN)))
    else:
        print("  Modelo     : {}".format(c("Não encontrado", C.GRAY)))

    print("  Histórico  : {} mensagens".format(len(hist)))

    # Modo activo
    if ok_key:
        modo = c("OpenAI GPT", C.GREEN, C.BOLD)
    elif hf_key:
        modo = c("HuggingFace", C.GREEN, C.BOLD)
    elif MODELO_PATH.exists():
        modo = c("Offline GGUF", C.YELLOW, C.BOLD)
    else:
        modo = c("SEM MODO ACTIVO", C.RED, C.BOLD)
    print("\n  Modo activo: {}\n".format(modo))

def config_get(cfg, chave_cfg, chave_env):
    return cfg.get(chave_cfg, os.environ.get(chave_env, "")).strip()

# ════════════════════════════════════════════
# COMANDO: --key
# ════════════════════════════════════════════
def cmd_set_key(provider, chave):
    cfg = carregar_config()
    p   = provider.lower()
    if p in ["openai", "gpt"]:
        cfg["openai_key"] = chave
        print(c("\n  Chave OpenAI guardada.\n", C.GREEN))
    elif p in ["hf", "huggingface"]:
        cfg["hf_key"] = chave
        print(c("\n  Chave HuggingFace guardada.\n", C.GREEN))
    else:
        print(c("\n  Provider desconhecido. Use 'openai' ou 'hf'.\n", C.RED))
        return
    salvar_config(cfg)

# ════════════════════════════════════════════
# COMANDO: --reset
# ════════════════════════════════════════════
def cmd_reset():
    mem = carregar_memoria()
    n   = len(mem.get("historico", []))
    mem["historico"] = []
    salvar_memoria(mem)
    print(c("\n  Histórico limpo ({} entradas).\n".format(n), C.GREEN))

# ════════════════════════════════════════════
# BANNER
# ════════════════════════════════════════════
def banner(usuario, modo_display):
    limpar()
    nome = usuario.get("nome", "utilizador").split()[0]
    print(c("""
  ╔═══════════════════════════════════════╗
  ║   ▄▀▄ ▀█▀ █░█ █▀▀ █▄░█ ▄▀▄           ║
  ║   █▀█  █  █▀█ █▀▀ █░▀█ █▀█           ║
  ║   ▀░▀  ▀  ▀░▀ ▀▀▀ ▀░░▀ ▀░▀           ║
  ║         Assistente Pessoal           ║
  ╚═══════════════════════════════════════╝
""", C.CYAN))
    print("  Olá, {}.".format(c(nome, C.WHITE, C.BOLD)))
    print("  Modo: {}".format(c(modo_display, C.CYAN)))
    print(c("  /ajuda  /status  /perfil  /limpar  /sair", C.GRAY))
    print(c("  " + "─" * 41, C.GRAY))
    print()

# ════════════════════════════════════════════
# LOOP DE CHAT
# ════════════════════════════════════════════
BADGES = {
    "openai":      c(" GPT ", C.GREEN),
    "huggingface": c(" HF  ", C.BLUE),
    "offline":     c(" OFF ", C.YELLOW),
    "fallback":    c(" --- ", C.RED),
}

def loop_chat():
    mem    = carregar_memoria()
    cfg    = carregar_config()
    u      = mem.get("usuario", {})

    ok_key = config_get(cfg, "openai_key", "OPENAI_API_KEY")
    hf_key = config_get(cfg, "hf_key",     "HF_API_KEY")

    if ok_key:          modo_d = "OpenAI GPT"
    elif hf_key:        modo_d = "HuggingFace"
    elif MODELO_PATH.exists(): modo_d = "Offline GGUF"
    else:               modo_d = "Sem modo — configura API"

    banner(u, modo_d)

    while True:
        try:
            entrada = input(c("  Você  → ", C.WHITE, C.BOLD)).strip()
        except (KeyboardInterrupt, EOFError):
            print("\n  " + c("Athena:", C.CYAN, C.BOLD) + " Até logo.\n")
            break

        if not entrada:
            continue

        cmd = entrada.lower()

        if cmd in ["/sair", "/exit", "/q"]:
            print("  " + c("Athena:", C.CYAN, C.BOLD) + " Sessão encerrada.\n")
            break

        elif cmd in ["/ajuda", "/help"]:
            print(c("""
  ── COMANDOS ───────────────────────────────
  /status   Estado do sistema
  /perfil   Perfil do utilizador
  /limpar   Limpa histórico
  /modo     Verifica ligação e modo activo
  /sair     Encerra
  ───────────────────────────────────────────
""", C.GRAY))
            continue

        elif cmd == "/status":
            cmd_status()
            continue

        elif cmd == "/perfil":
            print()
            print(c("  ── PERFIL ─────────────────────────────────", C.GRAY))
            print("  Nome   : {}".format(c(u.get("nome","—"), C.WHITE, C.BOLD)))
            print("  Resumo : {}".format(c(u.get("resumo","—"), C.GRAY)))
            tracos = u.get("tracos", [])
            if tracos:
                print("  Traços : {}".format(c(", ".join(tracos), C.CYAN)))
            print(c("  ───────────────────────────────────────────", C.GRAY))
            print()
            continue

        elif cmd in ["/limpar", "/clear"]:
            n = len(mem.get("historico", []))
            mem["historico"] = []
            salvar_memoria(mem)
            print(c("  Histórico limpo ({} entradas).\n".format(n), C.GREEN))
            continue

        elif cmd == "/modo":
            online = tem_internet()
            print("\n  Internet : {}".format(
                c("Online", C.GREEN) if online else c("Offline", C.YELLOW)
            ))
            if ok_key:  print("  API      : {}".format(c("OpenAI activo", C.GREEN)))
            elif hf_key: print("  API      : {}".format(c("HuggingFace activo", C.GREEN)))
            else:        print("  API      : {}".format(c("Nenhuma chave", C.YELLOW)))
            print()
            continue

        # ── Gera resposta ─────────────────────────
        spin = Spinner("Athena a pensar")
        spin.start()
        try:
            resposta, modo_usado = responder(entrada, mem, cfg)
        except Exception as e:
            spin.stop()
            print("  " + c("Erro inesperado: {}".format(e), C.RED))
            log("Erro inesperado: {}".format(e))
            continue
        spin.stop()

        badge = BADGES.get(modo_usado, "")

        # Formata e indenta resposta
        linhas = []
        for linha in resposta.split("\n"):
            if len(linha) > 68:
                for sub in textwrap.wrap(linha, width=68):
                    linhas.append("  " + sub)
            else:
                linhas.append("  " + linha)

        print("\n  {} {}".format(c("Athena", C.CYAN, C.BOLD), badge))
        print(c("  " + "─" * 41, C.GRAY))
        print("\n".join(linhas))
        print(c("  " + "─" * 41, C.GRAY))
        print()

# ════════════════════════════════════════════
# PONTO DE ENTRADA
# ════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(
        description="Athena v{} — Assistente Pessoal Híbrida".format(VERSION),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
          Exemplos:
            python athena.py
            python athena.py --status
            python athena.py --reset
            python athena.py --key hf hf_XXXXXXXXX
            python athena.py --key openai sk-XXXXXXXXX
        """)
    )
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--reset",  action="store_true")
    parser.add_argument("--key", nargs=2, metavar=("PROVIDER", "CHAVE"))

    args = parser.parse_args()

    if args.status:
        cmd_status()
    elif args.reset:
        cmd_reset()
    elif args.key:
        cmd_set_key(args.key[0], args.key[1])
    else:
        loop_chat()

if __name__ == "__main__":
    main()
