import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER)


def enviar_codigo_recuperacao(destinatario: str, codigo: str, nome: str | None = None):
    """
    Envia o código de recuperação por e-mail via Gmail SMTP.
    Imprime cada passo no terminal para facilitar o debug: se algo
    der errado, vai ficar claro exatamente em qual ponto falhou.
    """
    print(f"[email_service] Iniciando envio de código para {destinatario}...")

    if not SMTP_USER or not SMTP_PASSWORD:
        print("[email_service] ERRO: SMTP_USER ou SMTP_PASSWORD não configurados no .env")
        raise RuntimeError("SMTP_USER e SMTP_PASSWORD não foram configurados no .env")

    print(f"[email_service] Config: host={SMTP_HOST} porta={SMTP_PORT} user={SMTP_USER} "
          f"senha_tem_espaco={' ' in SMTP_PASSWORD} tamanho_senha={len(SMTP_PASSWORD)}")

    nome_exibicao = nome or "cliente"

    mensagem = EmailMessage()
    mensagem["Subject"] = "Código de recuperação de senha - Restaurante"
    mensagem["From"] = SMTP_FROM
    mensagem["To"] = destinatario
    mensagem.set_content(
        f"Olá, {nome_exibicao}!\n\n"
        f"Seu código de recuperação de senha é: {codigo}\n\n"
        "Esse código é válido por 10 minutos.\n"
        "Se você não solicitou a recuperação de senha, ignore este e-mail.\n\n"
        "Restaurante"
    )

    try:
        print(f"[email_service] Conectando em {SMTP_HOST}:{SMTP_PORT}...")
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as servidor:
            print("[email_service] Conectado. Fazendo login...")
            servidor.login(SMTP_USER, SMTP_PASSWORD)
            print("[email_service] Login OK. Enviando mensagem...")
            servidor.send_message(mensagem)
            print("[email_service] E-mail enviado com sucesso!")
    except smtplib.SMTPAuthenticationError as e:
        print(f"[email_service] ERRO DE AUTENTICAÇÃO: {e}")
        print("[email_service] Isso geralmente significa: senha de app errada/expirada, "
              "ou SMTP_USER não é o e-mail dono dessa senha de app.")
        raise
    except Exception as e:
        print(f"[email_service] ERRO INESPERADO ao enviar e-mail: {type(e).__name__}: {e}")
        raise
