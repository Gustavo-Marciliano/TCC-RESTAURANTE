import logging

import requests

import settings

logger = logging.getLogger(__name__)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def enviar_codigo_recuperacao(destinatario: str, codigo: str, nome: str | None = None) -> None:
    """
    Envia o código de recuperação pela API HTTP do Brevo (HTTPS, porta 443).
    SMTP direto não é usado porque o plano gratuito do Render bloqueia as
    portas 25/465/587.
    """
    if not settings.BREVO_API_KEY or not settings.EMAIL_FROM:
        raise RuntimeError("BREVO_API_KEY e EMAIL_FROM não foram configurados")

    nome_exibicao = nome or "cliente"
    payload = {
        "sender": {"name": settings.EMAIL_FROM_NOME, "email": settings.EMAIL_FROM},
        "to": [{"email": destinatario, "name": nome_exibicao}],
        "subject": "Código de recuperação de senha - Restaurante",
        "htmlContent": (
            f"<p>Olá, {nome_exibicao}!</p>"
            f"<p>Seu código de recuperação de senha é: <strong>{codigo}</strong></p>"
            "<p>Esse código é válido por 10 minutos.</p>"
            "<p>Se você não solicitou a recuperação de senha, ignore este e-mail.</p>"
        ),
    }
    headers = {"accept": "application/json", "api-key": settings.BREVO_API_KEY, "content-type": "application/json"}

    resposta = requests.post(BREVO_URL, json=payload, headers=headers, timeout=15)
    if resposta.status_code >= 400:
        logger.error("Brevo recusou o envio: status=%s corpo=%s", resposta.status_code, resposta.text)
        resposta.raise_for_status()
    logger.info("E-mail de recuperação enviado (status=%s)", resposta.status_code)
