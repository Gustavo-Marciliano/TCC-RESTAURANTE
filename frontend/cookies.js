/**
 * Aviso de cookies (LGPD).
 *
 * Hoje o site só usa cookies ESSENCIAIS (o de login), que não dependem de
 * consentimento. A escolha fica registrada para o futuro:
 *   - Aceitar : cookies essenciais + opcionais (hoje não há nenhum opcional).
 *   - Recusar : somente os essenciais. O site, o login e o cadastro funcionam normalmente.
 * Quando existir algo opcional (ex.: estatísticas), é só checar
 * consentimentoCookies.permiteOpcionais() antes de ativá-lo.
 *
 * A escolha fica no localStorage e é perguntada de novo depois de 12 meses.
 * Para reabrir o aviso (ex.: link "Gerenciar cookies"): consentimentoCookies.abrir()
 */
(function () {
    const CHAVE = "restaurante_cookies";
    const VALIDADE_MS = 365 * 24 * 60 * 60 * 1000;

    function obter() {
        try {
            const salvo = JSON.parse(localStorage.getItem(CHAVE));
            if (!salvo || Date.now() - new Date(salvo.data).getTime() > VALIDADE_MS) return null;
            return salvo.escolha === "aceito" || salvo.escolha === "recusado" ? salvo.escolha : null;
        } catch {
            return null;
        }
    }

    function salvar(escolha) {
        try {
            localStorage.setItem(CHAVE, JSON.stringify({ escolha, data: new Date().toISOString() }));
        } catch {
            // navegador sem localStorage: o aviso volta na próxima página
        }
    }

    const CSS = `
    .ck-aviso{position:fixed;left:16px;right:16px;bottom:16px;max-width:560px;margin:0 auto;z-index:1000;
      background:#18181b;color:#f3f5f7;border:1px solid #670101;border-radius:14px;padding:18px 20px;
      box-shadow:0 10px 40px rgba(0,0,0,.45);font:14px/1.5 'Montserrat',sans-serif}
    .ck-aviso h2{font-size:15px;margin:0 0 6px;color:#fbbf24}
    .ck-aviso p{margin:0 0 14px;color:#d4d4d8}
    .ck-aviso a{color:#fbbf24;text-decoration:underline}
    .ck-botoes{display:flex;gap:10px;justify-content:flex-end;flex-wrap:wrap}
    .ck-botoes button{cursor:pointer;border-radius:8px;padding:9px 18px;font:600 13px 'Montserrat',sans-serif;border:1px solid #d97706}
    .ck-recusar{background:transparent;color:#f3f5f7}
    .ck-aceitar{background:#d97706;color:#fff}
    .ck-botoes button:focus-visible{outline:2px solid #fbbf24;outline-offset:2px}
    @media (max-width:768px){.ck-aviso{bottom:84px}} /* acima do menu inferior do celular */
    `;

    let aviso = null;

    function fechar() {
        if (aviso) aviso.remove();
        aviso = null;
    }

    function escolher(escolha) {
        salvar(escolha);
        fechar();
    }

    function criarElemento(tag, props = {}, texto = "") {
        const el = Object.assign(document.createElement(tag), props);
        if (texto) el.textContent = texto;
        return el;
    }

    function abrir() {
        if (aviso) return;

        if (!document.getElementById("ck-estilo")) {
            document.head.appendChild(criarElemento("style", { id: "ck-estilo" }, CSS));
        }

        aviso = criarElemento("div", { className: "ck-aviso" });
        aviso.setAttribute("role", "dialog");
        aviso.setAttribute("aria-label", "Aviso de cookies");

        const texto = criarElemento("p");
        texto.append(
            "Usamos cookies essenciais, necessários para manter você conectado depois do login. " +
                "Não usamos cookies de publicidade nem de rastreamento. Ao recusar, mantemos somente os " +
                "essenciais e o site continua funcionando normalmente. Saiba mais na "
        );
        texto.appendChild(criarElemento("a", { href: "politica.html" }, "Política de Privacidade"));
        texto.append(".");

        const recusar = criarElemento("button", { type: "button", className: "ck-recusar" }, "Recusar");
        const aceitar = criarElemento("button", { type: "button", className: "ck-aceitar" }, "Aceitar");
        recusar.addEventListener("click", () => escolher("recusado"));
        aceitar.addEventListener("click", () => escolher("aceito"));

        const botoes = criarElemento("div", { className: "ck-botoes" });
        botoes.append(recusar, aceitar);
        aviso.append(criarElemento("h2", {}, "Cookies"), texto, botoes);
        document.body.appendChild(aviso);
    }

    window.consentimentoCookies = {
        obter,
        abrir,
        permiteOpcionais: () => obter() === "aceito",
    };

    if (obter() === null) {
        if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", abrir);
        else abrir();
    }
})();
