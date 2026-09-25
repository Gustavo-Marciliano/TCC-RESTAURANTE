import os

import requests
from dotenv import load_dotenv

load_dotenv()

BREVO_API_KEY = os.getenv("BREVO_API_KEY")
EMAIL_FROM = os.getenv("EMAIL_FROM")
EMAIL_FROM_NOME = os.getenv("EMAIL_FROM_NOME", "Restaurante")

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def enviar_codigo_recuperacao(destinatario: str, codigo: str, nome: str | None = None):
    """
    Envia o código de recuperação por e-mail usando a API HTTP do Brevo
    (porta 443/HTTPS). Não usamos SMTP direto (portas 25/465/587) porque
    o plano gratuito da Render bloqueia esse tipo de conexão de saída
    desde set/2025 — a API HTTP contorna esse bloqueio.
    Cada etapa é impressa no terminal/logs para facilitar o debug.
    """
    print(f"[email_service] Iniciando envio de código para {destinatario}...")

    if not BREVO_API_KEY or not EMAIL_FROM:
        print("[email_service] ERRO: BREVO_API_KEY ou EMAIL_FROM não configurados no .env")
        raise RuntimeError("BREVO_API_KEY e EMAIL_FROM não foram configurados no .env")

    nome_exibicao = nome or "cliente"

    payload = {
        "sender": {"name": EMAIL_FROM_NOME, "email": EMAIL_FROM},
        "to": [{"email": destinatario, "name": nome_exibicao}],
        "subject": "Código de recuperação de senha - Restaurante",
        "htmlContent": (
            f"<p>Olá, {nome_exibicao}!</p>"
            f"<p>Seu código de recuperação de senha é: <strong>{codigo}</strong></p>"
            "<p>Esse código é válido por 10 minutos.</p>"
            "<p>Se você não solicitou a recuperação de senha, ignore este e-mail.</p>"
        ),
    }

    headers = {
        "accept": "application/json",
        "api-key": BREVO_API_KEY,
        "content-type": "application/json",
    }

    try:
        print("[email_service] Chamando a API do Brevo (https://api.brevo.com)...")
        resposta = requests.post(BREVO_URL, json=payload, headers=headers, timeout=15)

        if resposta.status_code >= 400:
            print(f"[email_service] ERRO da API do Brevo: status={resposta.status_code} corpo={resposta.text}")
            resposta.raise_for_status()

        print(f"[email_service] E-mail enviado com sucesso! (status={resposta.status_code})")

    except requests.exceptions.RequestException as e:
        print(f"[email_service] ERRO ao chamar a API do Brevo: {type(e).__name__}: {e}")
        raise
