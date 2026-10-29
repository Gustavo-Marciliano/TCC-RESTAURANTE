/**
 * api.js
 * -----------------------------------------------------------------------
 * Arquivo compartilhado por todas as páginas do site. Centraliza:
 *   - endereço da API e chamadas HTTP (fetch)
 *   - sessão do usuário (login por cookie HttpOnly; o navegador envia o cookie sozinho)
 *   - mapeamento entre as categorias do cardápio (frontend) e os tipos de
 *     produto que existem no backend
 *   - helpers de formatação (moeda, status de pedido/reserva)
 *
 * Inclua este arquivo ANTES do script de cada página:
 *   <script src="api.js"></script>
 * -----------------------------------------------------------------------
 */

// ---------------------------------------------------------------------------
// Endereço da API.
//
//  1) Página servida pelo próprio backend (ex.: o site no Render, ou
//     http://127.0.0.1:8000 rodando local): a API é o MESMO endereço da página.
//  2) Front aberto em outro servidor local (Live Server na 5500, etc.):
//     usa o backend local em URL_BACKEND_LOCAL.
//  3) Front hospedado em qualquer OUTRO lugar (Static Site, Netlify, domínio
//     próprio, GitHub Pages...): usa a URL do backend no Render.
//
// Se o endereço do seu serviço no Render mudar, troque só URL_BACKEND_PRODUCAO.
// ---------------------------------------------------------------------------
const URL_BACKEND_LOCAL = "http://127.0.0.1:8000";
const URL_BACKEND_PRODUCAO = "https://tcc-restaurante-8ecn.onrender.com";

const ehLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const servidoPeloBackend = ehLocal
    ? window.location.port === "8000"
    : window.location.origin === new URL(URL_BACKEND_PRODUCAO).origin;
const API_BASE_URL = servidoPeloBackend
    ? window.location.origin
    : ehLocal
    ? URL_BACKEND_LOCAL
    : URL_BACKEND_PRODUCAO;

// ---------------------------------------------------------------------------
// Sessão do usuário
//
// O login fica em cookies HttpOnly gravados pelo servidor: o JavaScript da
// página NÃO enxerga o token (por isso um XSS não consegue roubá-lo).
// No localStorage guardamos só um "recibo" sem segredo ({ nome, tipo_usuario })
// para a interface saber se há alguém logado e qual menu mostrar. Quem decide
// de verdade se a sessão vale é o servidor (resposta 401 limpa o recibo).
// ---------------------------------------------------------------------------
const SESSAO_STORAGE_KEY = "restaurante_usuario";

// Versões antigas guardavam o token no localStorage: apaga se ainda existir.
localStorage.removeItem("restaurante_auth");

function salvarSessao(dadosLogin) {
    localStorage.setItem(
        SESSAO_STORAGE_KEY,
        JSON.stringify({ nome: dadosLogin.nome, tipo_usuario: dadosLogin.tipo_usuario })
    );
}

function obterSessao() {
    try {
        return JSON.parse(localStorage.getItem(SESSAO_STORAGE_KEY));
    } catch {
        return null;
    }
}

function limparSessao() {
    localStorage.removeItem(SESSAO_STORAGE_KEY);
}

function estaLogado() {
    return !!obterSessao();
}

async function logout() {
    try {
        await fetch(`${API_BASE_URL}/auth/logout`, {
            method: "POST",
            credentials: "include",
            headers: { "X-Requested-With": "fetch" },
        });
    } catch {
        // sem rede: ainda assim encerramos a sessão deste lado
    }
    limparSessao();
    window.location.href = "login.html";
}

/**
 * Recria os ícones da lucide-icons se a biblioteca tiver carregado.
 * Evita que a página quebre inteira caso o CDN de ícones não carregue.
 */
function criarIconesSeDisponivel() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
        window.lucide.createIcons();
    }
}

/**
 * Garante que a página só seja usada por quem está logado.
 * Se não estiver, manda para o login guardando a página atual para
 * voltar automaticamente depois do login.
 */
function exigirLogin() {
    if (!estaLogado()) {
        const paginaAtual = window.location.pathname.split("/").pop() || "index.html";
        window.location.href = `login.html?redirect=${encodeURIComponent(paginaAtual)}`;
    }
}

/**
 * As telas de Pedidos e Reservas são feitas para CLIENTES. Se uma conta de
 * Funcionário/Administrador estiver logada, mostramos uma explicação amigável
 * em vez do erro técnico da API.
 *
 * Retorna true se a página pode seguir carregando normalmente (é cliente).
 */
function bloquearSeNaoForCliente(idContainer) {
    const sessao = obterSessao();
    if (!sessao || sessao.tipo_usuario === "Cliente") return true;

    const container = document.getElementById(idContainer);
    if (container) {
        container.innerHTML = `
            <div class="banner-mensagem info visivel">
                Esta conta está logada como <strong>${sessao.tipo_usuario}</strong>.
                As telas de <em>Pedidos</em> e <em>Reservas</em> deste site são feitas
                para clientes. Para cardápio, mesas, comandas e pedidos da equipe, use o
                <a href="painel.html"><strong>Painel da equipe</strong></a>.
            </div>
        `;
    }
    return false;
}

// Transforma o "detail" de erro da API (texto, ou lista no caso de 422) em texto legível
function mensagemDeErro(detail, status) {
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length) {
        return detail.map((d) => `${(d.loc || []).slice(-1)[0] || "campo"}: ${d.msg}`).join(". ");
    }
    return `Erro ${status} ao falar com o servidor`;
}

// ---------------------------------------------------------------------------
// Helper central para chamar a API. Envia os cookies (credentials) e o
// cabeçalho X-Requested-With (proteção CSRF do backend). Se a sessão expirar
// no meio da navegação, renova sozinho com o cookie de renovação (7 dias).
// ---------------------------------------------------------------------------
let renovacaoEmAndamento = null;

function renovarSessao() {
    // várias chamadas podem receber 401 ao mesmo tempo: todas esperam a mesma renovação
    renovacaoEmAndamento ??= fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "X-Requested-With": "fetch" },
    })
        .then((r) => r.ok)
        .catch(() => false)
        .finally(() => {
            renovacaoEmAndamento = null;
        });
    return renovacaoEmAndamento;
}

async function apiFetch(caminho, opcoes = {}, _jaRenovou = false) {
    const headers = { "Content-Type": "application/json", "X-Requested-With": "fetch", ...(opcoes.headers || {}) };

    let resposta;
    try {
        resposta = await fetch(`${API_BASE_URL}${caminho}`, { ...opcoes, headers, credentials: "include" });
    } catch {
        throw new Error("Não foi possível conectar ao servidor. Verifique se a API está rodando em " + API_BASE_URL);
    }

    const ehRotaDeLogin = caminho.startsWith("/auth/login");
    if (resposta.status === 401 && !_jaRenovou && !ehRotaDeLogin && estaLogado() && (await renovarSessao())) {
        return apiFetch(caminho, opcoes, true);
    }

    const texto = await resposta.text();
    let corpo = null;
    if (texto) {
        try {
            corpo = JSON.parse(texto);
        } catch {
            corpo = texto;
        }
    }

    if (!resposta.ok) {
        if (resposta.status === 401 && !ehRotaDeLogin) limparSessao();
        const erro = new Error(mensagemDeErro(corpo && corpo.detail, resposta.status));
        erro.status = resposta.status;
        throw erro;
    }

    return corpo;
}

// ---------------------------------------------------------------------------
// Categorias do cardápio <-> tipos de produto do backend
// -----------------------------------------------------------------------
// O backend guarda 4 tipos de produto (ver constants.py) e o banco de dados
// usa ESTES números — não troque sem converter os produtos já cadastrados:
//   PRATO(0) -> "Pratos Principais" | BEBIDA(1) -> "Bebidas"
//   SOBREMESA(2) -> "Sobremesas"    | ENTRADA(3) -> "Entradas"
// ---------------------------------------------------------------------------
const TIPO_PARA_CATEGORIA = { 3: "entradas", 0: "principais", 1: "bebidas", 2: "sobremesas" };
const CATEGORIA_PARA_TIPO = { entradas: 3, principais: 0, bebidas: 1, sobremesas: 2 };

// Imagem ilustrativa por categoria. Usada apenas como RESERVA (fallback)
// para produtos que ainda não têm uma foto própria cadastrada, ou caso a
// foto do produto falhe ao carregar.
const IMG_POR_CATEGORIA = {
    entradas: "https://images.unsplash.com/photo-1572695157366-5e585ab2b69f?auto=format&fit=crop&w=600&q=80",
    principais: "https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=600&q=80",
    bebidas: "https://images.unsplash.com/photo-1544145945-f90425340c7e?auto=format&fit=crop&w=600&q=80",
    sobremesas: "https://images.unsplash.com/photo-1541783245831-57d6fb0926d3?auto=format&fit=crop&w=600&q=80",
};

/**
 * Retorna a foto a usar para um produto: a foto própria dele
 * (produto.imagem_url), quando existir, ou a imagem genérica da categoria
 * como reserva.
 */
function getImagemProduto(produto, categoria) {
    return (produto && produto.imagem_url) || IMG_POR_CATEGORIA[categoria];
}

/** Busca os produtos na API e já organiza por categoria do frontend. */
async function carregarProdutosPorCategoria() {
    const produtos = await apiFetch("/produtos/");
    const porCategoria = { entradas: [], principais: [], bebidas: [], sobremesas: [] };
    produtos.forEach((produto) => {
        if (!produto.disponivel) return;
        const categoria = TIPO_PARA_CATEGORIA[produto.tipo];
        if (categoria) porCategoria[categoria].push(produto);
    });
    return porCategoria;
}

// ---------------------------------------------------------------------------
// Formatação
// ---------------------------------------------------------------------------
function formatarMoeda(valor) {
    return `R$ ${Number(valor).toFixed(2).replace(".", ",")}`;
}

const STATUS_PEDIDO = {
    0: { texto: "Pendente", cor: "#f6ad55" },
    1: { texto: "Em preparo", cor: "#63b3ed" },
    2: { texto: "Concluído", cor: "#48bb78" },
    3: { texto: "Cancelado", cor: "#a0aec0" },
};

const STATUS_RESERVA = {
    1: { texto: "Ativa", cor: "#48bb78" },
    0: { texto: "Cancelada", cor: "#a0aec0" },
};

// ---------------------------------------------------------------------------
// Atualiza a barra de navegação de acordo com o estado de login.
// Funciona tanto no menu de topo (index/login/cadastro/cardápio) quanto na
// barra lateral (pedidos/reservas) - sem trocar o tipo de nenhum elemento,
// só o texto/comportamento dos links que já existem.
// ---------------------------------------------------------------------------
function atualizarNavAuth() {
    // --- Menu de topo (ul.auth com links "Login" / "Cadastro") ---
    const listaAuth = document.querySelector("ul.auth");
    if (listaAuth && estaLogado()) {
        // Logado: em vez de "Login" virar "Sair", a barra de topo passa a
        // mostrar só um ícone de usuário levando direto para "Minha Conta".
        listaAuth.innerHTML = `
            <li>
                <a href="conta.html" class="btn-conta" title="Minha Conta" aria-label="Minha Conta">
                    <img src="img/user-icon.png" alt="Minha Conta">
                </a>
            </li>
        `;
    }

    // --- Equipe (funcionário/admin): atalho para o painel no menu de topo ---
    const menuTopo = document.querySelector("ul.menu");
    const sessao = obterSessao();
    if (menuTopo && sessao && ["Funcionário", "Administrador"].includes(sessao.tipo_usuario) && !menuTopo.querySelector(".link-painel")) {
        menuTopo.insertAdjacentHTML("beforeend", '<li class="link-painel"><a href="painel.html">Painel da equipe</a></li>');
    }

    // --- Barra lateral (a.sidebar-item com ícones "user" e "log-out") ---
    document.querySelectorAll("a.sidebar-item").forEach((link) => {
        const icone = link.querySelector("[data-lucide]");
        if (!icone) return;
        const nomeIcone = icone.getAttribute("data-lucide");

        if (nomeIcone === "log-out") {
            link.addEventListener("click", (evento) => {
                evento.preventDefault();
                logout();
            });
        }
    });
}
