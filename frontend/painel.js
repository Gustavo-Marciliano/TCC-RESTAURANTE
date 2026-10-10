/**
 * painel.js — Painel da equipe (funcionário / administrador)
 * -----------------------------------------------------------------------
 * Usa o api.js (token, refresh automático, apiFetch, formatarMoeda...).
 * Tudo que antes só dava para fazer pelo /docs da API agora é feito aqui.
 *
 * Permissões (iguais às do backend; o servidor sempre confere de novo):
 *   Funcionário: pedidos, comandas, reservas (cancelar), cardápio (criar/editar)
 *   Administrador: tudo isso + excluir coisas, mesas e usuários
 * -----------------------------------------------------------------------
 */
"use strict";

// Espelha backend/constants.py
const NOME_TIPO_USUARIO = { 0: "Cliente", 1: "Funcionário", 2: "Administrador" };
// A numeração dos tipos vem do api.js (CATEGORIA_PARA_TIPO), que reflete o banco.
const ROTULO_CATEGORIA = { entradas: "Entradas", principais: "Pratos principais", bebidas: "Bebidas", sobremesas: "Sobremesas" };
const CATEGORIAS = ["entradas", "principais", "bebidas", "sobremesas"].map((c) => [String(CATEGORIA_PARA_TIPO[c]), ROTULO_CATEGORIA[c]]); // [[tipo, nome]] na ordem do cardápio
const NOME_TIPO_PRODUTO = Object.fromEntries(CATEGORIAS);
const ORDEM_TIPO = Object.fromEntries(CATEGORIAS.map(([t], i) => [t, i]));
const ETQ_PEDIDO = {
    0: { t: "Novo", c: "aviso" },
    1: { t: "Em preparo", c: "info" },
    2: { t: "Concluído", c: "ok" },
    3: { t: "Cancelado", c: "off" },
};
const ADMIN_PADRAO_EMAIL = "admin@restaurante.com";
const FOTO_RESERVA =
    "data:image/svg+xml;utf8," +
    encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400"><rect width="100%" height="100%" fill="#1f1f24"/><text x="50%" y="50%" fill="#555" font-family="sans-serif" font-size="22" text-anchor="middle">sem foto</text></svg>'
    );

const S = {
    usuario: null,
    admin: false,
    clientes: new Map(),
    produtos: [],
    comandas: [],
    timer: null,
    tok: 0,
    aoFecharModal: null,
    f: { pedidos: "ativos", reservas: "ativas", cardapio: { cat: "todos", busca: "" }, usuarios: "todos", mesaData: "" },
};

/* ===================================================================== */
/* Utilitários                                                           */
/* ===================================================================== */
const $ = (sel, raiz = document) => raiz.querySelector(sel);
const esc = (v) =>
    String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ic = (nome) => `<i data-lucide="${nome}"></i>`;
const moeda = (v) => formatarMoeda(v);
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;

function fmtDataHora(iso) {
    const d = new Date(iso);
    return `${d.toLocaleDateString("pt-BR")} às ${d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`;
}
function mesmoDia(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}
function agoraParaInput() {
    const d = new Date();
    d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 16);
}

const api = {
    get: (p) => apiFetch(p),
    post: (p, corpo) => apiFetch(p, { method: "POST", body: corpo === undefined ? undefined : JSON.stringify(corpo) }),
    put: (p, corpo) => apiFetch(p, { method: "PUT", body: JSON.stringify(corpo) }),
    del: (p) => apiFetch(p, { method: "DELETE" }),
};

function aviso(msg, tipo = "info") {
    const t = document.createElement("div");
    t.className = `toast ${tipo}`;
    t.textContent = msg;
    $("#avisos").append(t);
    setTimeout(() => t.remove(), tipo === "erro" ? 7000 : 3800);
}

function sessaoExpirada() {
    limparSessao();
    location.href = "login.html?redirect=painel.html";
}

function tratarErro(err, form) {
    if (err && err.status === 401) return sessaoExpirada();
    const msg = (err && err.message) || "Algo deu errado. Tente de novo.";
    const caixa = form && $(".erro-form", form);
    if (caixa) {
        caixa.textContent = msg;
        caixa.classList.add("visivel");
    } else {
        aviso(msg, "erro");
    }
}

/* ---------- Modal ---------- */
function modal({ titulo, corpo, rodape = "", larg = 560 }) {
    fecharModal();
    const m = document.createElement("div");
    m.className = "modal-fundo";
    m.innerHTML = `
        <div class="modal" role="dialog" aria-modal="true" aria-label="${esc(titulo)}" style="max-width:${larg}px">
            <header><h2>${esc(titulo)}</h2>
                <button class="icone" data-acao="fechar-modal" aria-label="Fechar">${ic("x")}</button></header>
            <div class="modal-corpo">${corpo}</div>
            ${rodape ? `<footer>${rodape}</footer>` : ""}
        </div>`;
    m.addEventListener("mousedown", (e) => {
        if (e.target === m) fecharModal();
    });
    $("#modais").append(m);
    criarIconesSeDisponivel();
    const primeiro = m.querySelector("input:not([type=hidden]),select,textarea");
    if (primeiro) primeiro.focus();
    return m;
}
function fecharModal() {
    const cb = S.aoFecharModal;
    S.aoFecharModal = null;
    $("#modais").innerHTML = "";
    if (cb) cb();
}
function confirmar({ titulo, texto, rotulo = "Confirmar", perigo = false }) {
    return new Promise((resolve) => {
        const m = modal({
            titulo,
            larg: 440,
            corpo: `<p class="texto-modal">${texto}</p>`,
            rodape: `<button class="btn" data-acao="fechar-modal">Voltar</button>
                     <button class="btn ${perigo ? "perigo" : "primario"}" id="confirmarOk">${esc(rotulo)}</button>`,
        });
        let confirmado = false;
        $("#confirmarOk", m).onclick = () => {
            confirmado = true;
            fecharModal();
            resolve(true);
        };
        S.aoFecharModal = () => {
            if (!confirmado) resolve(false);
        };
    });
}

/* ---------- Dados compartilhados ---------- */
async function carregarProdutos() {
    S.produtos = await api.get("/produtos/");
    return S.produtos;
}
async function listarComandas() {
    S.comandas = (await api.get("/comandas/")).sort((a, b) => a.numero - b.numero);
    return S.comandas;
}
async function nomesClientes(ids) {
    const faltam = [...new Set(ids)].filter((id) => id != null && !S.clientes.has(id));
    await Promise.all(
        faltam.map(async (id) => {
            try {
                S.clientes.set(id, await api.get(`/auth/clientes/${id}`));
            } catch (e) {
                if (e.status === 401) throw e;
                S.clientes.set(id, { nome: `Cliente nº ${id}`, contato: "", email: "" });
            }
        })
    );
}
const cliente = (id) => S.clientes.get(id) || { nome: `Cliente nº ${id}`, contato: "" };
const produtoPorId = (id) => S.produtos.find((p) => p.id === id);
const numeroComanda = (idComanda) => (S.comandas.find((c) => c.id === idComanda) || {}).numero ?? idComanda;

function itensHtml(p) {
    if (!p.itens.length) return `<li><span class="vazio-item">Nenhum item ainda</span></li>`;
    return p.itens
        .map((it) => {
            const prod = produtoPorId(it.id_produto);
            return `<li>
                <span class="nome"><b>${it.quantidade}×</b> ${esc(prod ? prod.nome : `Produto ${it.id_produto}`)}
                    ${it.observacao ? `<em>${esc(it.observacao)}</em>` : ""}</span>
                <span class="preco">${moeda(it.quantidade * it.preco_unitario)}</span>
                ${p.status === 0 ? `<button class="icone mini perigo" data-acao="item-remover" data-id="${it.id}" title="Remover item" aria-label="Remover item">${ic("x")}</button>` : ""}
            </li>`;
        })
        .join("");
}
const resumoItens = (p) =>
    p.itens.length ? p.itens.map((i) => `${i.quantidade}× ${(produtoPorId(i.id_produto) || { nome: "?" }).nome}`).join(", ") : "Sem itens";

/* ---------- Estrutura de página ---------- */
function pagina({ titulo, sub = "", acoes = "", corpo }) {
    return `<div class="pagina-topo"><div><h1>${esc(titulo)}</h1>${sub ? `<p>${sub}</p>` : ""}</div>
            <div class="acoes">${acoes}</div></div>${corpo}`;
}
const vazio = (titulo, texto, botao = "") => `<div class="vazio"><strong>${esc(titulo)}</strong>${texto}${botao}</div>`;
const botaoAtualizar = () => `<span class="atualizado" id="horaAtualizado"></span>
    <button class="btn" data-acao="atualizar">${ic("refresh-cw")} Atualizar</button>`;

/* ===================================================================== */
/* Telas                                                                 */
/* ===================================================================== */

/* ---------- Início ---------- */
async function viewInicio() {
    const [pedidos, comandas, reservas, mesas] = await Promise.all([
        api.get("/pedidos/listar"),
        listarComandas(),
        api.get("/reservas/"),
        api.get("/mesas/"),
        carregarProdutos(),
    ]);
    const novos = pedidos.filter((p) => p.status === 0);
    const preparo = pedidos.filter((p) => p.status === 1);
    const fila = [...novos, ...preparo].sort((a, b) => a.id - b.id);
    const ocupadas = comandas.filter((c) => c.status === 0).length;
    const hoje = new Date();
    const reservasHoje = reservas
        .filter((r) => r.status === 1 && mesmoDia(new Date(r.data_reserva), hoje))
        .sort((a, b) => new Date(a.data_reserva) - new Date(b.data_reserva));
    const filaVisivel = fila.slice(0, 6);
    await nomesClientes([...filaVisivel.map((p) => p.id_cliente), ...reservasHoje.map((r) => r.id_cliente)]);

    const primeiroNome = S.usuario.nome.trim().split(" ")[0];
    const dataExtenso = hoje.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" });

    const avisoPadrao =
        S.usuario.email === ADMIN_PADRAO_EMAIL
            ? `<div class="aviso-conta">${ic("shield-alert")}<p><strong>Você está usando a conta padrão do sistema.</strong>
               Por segurança, crie sua própria conta de administrador em <a href="#equipe">Usuários</a>,
               entre com ela e exclua esta.</p></div>`
            : "";

    const filaHtml = filaVisivel.length
        ? filaVisivel
              .map(
                  (p) => `<div class="linha-item">
                <div class="info"><strong>Comanda ${numeroComanda(p.id_comanda)} · ${esc(cliente(p.id_cliente).nome)}</strong>
                    <span>${esc(resumoItens(p))}</span></div>
                <button class="btn pequeno primario" data-acao="pedido-avancar" data-id="${p.id}" data-status="${p.status}"
                    ${p.itens.length ? "" : "disabled"}>${p.status === 0 ? "Iniciar preparo" : "Concluir"}</button>
            </div>`
              )
              .join("") + (fila.length > 6 ? `<p style="margin-top:12px"><a href="#pedidos">Ver todos os ${fila.length} pedidos →</a></p>` : "")
        : vazio("Nenhum pedido na fila", "Quando chegar um pedido novo, ele aparece aqui.");

    const reservasHtml = reservasHoje.length
        ? reservasHoje
              .map((r) => {
                  const mesa = mesas.find((m) => m.id === r.id_mesa);
                  return `<div class="linha-item">
                <div class="info"><strong>${esc(cliente(r.id_cliente).nome)}</strong>
                    <span>${new Date(r.data_reserva).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })} · Mesa ${mesa ? mesa.numero : r.id_mesa}</span></div>
                <button class="btn pequeno" data-acao="comanda-abrir" data-cliente="${r.id_cliente}">Abrir comanda</button>
            </div>`;
              })
              .join("")
        : vazio("Sem reservas para hoje", "");

    return pagina({
        titulo: `Olá, ${primeiroNome}`,
        sub: dataExtenso.charAt(0).toUpperCase() + dataExtenso.slice(1),
        acoes: botaoAtualizar(),
        corpo: `${avisoPadrao}
        <div class="faixa">
            <a href="#pedidos" class="aviso"><b>${novos.length}</b><span>${novos.length === 1 ? "pedido novo" : "pedidos novos"}</span></a>
            <a href="#pedidos" class="info"><b>${preparo.length}</b><span>em preparo</span></a>
            <a href="#comandas" class="vinho"><b>${ocupadas}<small style="font-size:15px;color:var(--suave)"> de ${comandas.length}</small></b><span>comandas ocupadas</span></a>
            <a href="#reservas" class="ok"><b>${reservasHoje.length}</b><span>${reservasHoje.length === 1 ? "reserva hoje" : "reservas hoje"}</span></a>
        </div>
        <div class="colunas">
            <section class="cartao"><h2>Fila da cozinha</h2>${filaHtml}</section>
            <section class="cartao"><h2>Reservas de hoje</h2>${reservasHtml}</section>
        </div>
        <details class="cartao ajuda" style="margin-top:18px">
            <summary>${ic("circle-help")} Como funciona o dia a dia</summary>
            <ol>
                <li><strong>O cliente chega.</strong> <span>Em <em>Reservas</em> (ou aqui em cima), clique em “Abrir comanda”. O sistema escolhe sozinho a primeira comanda livre.</span></li>
                <li><strong>Lance os pedidos.</strong> <span>Em <em>Pedidos</em>, clique em “Novo pedido”, escolha a comanda e os itens do cardápio. Clientes também podem pedir pelo site.</span></li>
                <li><strong>Acompanhe o preparo.</strong> <span>Clique em “Iniciar preparo” quando a cozinha começar e em “Concluir” quando o pedido for entregue.</span></li>
                <li><strong>Feche a comanda.</strong> <span>Em <em>Comandas</em>, abra a comanda, confira o total consumido e clique em “Fechar comanda”. Ela fica livre para o próximo cliente.</span></li>
            </ol>
            <p class="nota">Cliente sem reserva? O sistema só abre comanda para quem já tem cadastro e fez ao menos uma reserva. Peça para ele reservar pelo site para daqui a alguns minutos.</p>
        </details>`,
    });
}

/* ---------- Pedidos ---------- */
function cartaoPedido(p) {
    const e = ETQ_PEDIDO[p.status] || ETQ_PEDIDO[0];
    const c = cliente(p.id_cliente);
    let botoes = "";
    if (p.status === 0) {
        botoes += `<button class="btn primario" data-acao="pedido-avancar" data-id="${p.id}" data-status="0"
            ${p.itens.length ? "" : 'disabled title="Adicione itens antes de iniciar o preparo"'}>Iniciar preparo</button>
            <button class="btn" data-acao="pedido-itens" data-id="${p.id}">${ic("plus")} Itens</button>`;
    }
    if (p.status === 1) botoes += `<button class="btn primario" data-acao="pedido-avancar" data-id="${p.id}" data-status="1">Concluir</button>`;
    if (p.status < 2) botoes += `<button class="btn fantasma perigo-texto" data-acao="pedido-cancelar" data-id="${p.id}">Cancelar</button>`;
    if (S.admin) botoes += `<button class="icone perigo" data-acao="pedido-excluir" data-id="${p.id}" title="Excluir definitivamente" aria-label="Excluir pedido">${ic("trash-2")}</button>`;
    return `<article class="pedido s${p.status}">
        <div class="pedido-cab">
            <div><h3>Comanda ${numeroComanda(p.id_comanda)} · Pedido ${p.id}</h3><small>${esc(c.nome)}</small></div>
            <span class="etiqueta ${e.c}">${e.t}</span>
        </div>
        <ul class="itens">${itensHtml(p)}</ul>
        <div class="pedido-rodape"><span class="total">${moeda(p.total)}</span>${botoes}</div>
    </article>`;
}

async function viewPedidos() {
    const [pedidos] = await Promise.all([api.get("/pedidos/listar"), listarComandas(), carregarProdutos()]);
    const por = {
        ativos: pedidos.filter((p) => p.status <= 1),
        concluidos: pedidos.filter((p) => p.status === 2),
        cancelados: pedidos.filter((p) => p.status === 3),
        todos: pedidos,
    };
    const f = por[S.f.pedidos] ? S.f.pedidos : "ativos";
    const lista = [...por[f]].sort((a, b) => (f === "ativos" ? a.id - b.id : b.id - a.id));
    await nomesClientes(lista.map((p) => p.id_cliente));

    const pilulas = [["ativos", "Em andamento"], ["concluidos", "Concluídos"], ["cancelados", "Cancelados"], ["todos", "Todos"]]
        .map(([k, nome]) => `<button class="pilula ${k === f ? "ativo" : ""}" data-acao="filtro" data-grupo="pedidos" data-valor="${k}">${nome}<span class="n">${por[k].length}</span></button>`)
        .join("");

    let corpo;
    if (!lista.length) {
        corpo = vazio("Nenhum pedido aqui", f === "ativos" ? "Quando um pedido for lançado, ele aparece nesta tela." : "");
    } else if (f === "ativos") {
        const novos = lista.filter((p) => p.status === 0);
        const prep = lista.filter((p) => p.status === 1);
        corpo = `<div class="colunas">
            <div class="coluna"><h2>Novos <span class="n">${novos.length}</span></h2><div class="pilha">${novos.map(cartaoPedido).join("") || vazio("Nada novo", "")}</div></div>
            <div class="coluna"><h2>Em preparo <span class="n">${prep.length}</span></h2><div class="pilha">${prep.map(cartaoPedido).join("") || vazio("Nada em preparo", "")}</div></div>
        </div>`;
    } else {
        corpo = `<div class="grade">${lista.map(cartaoPedido).join("")}</div>`;
    }

    return pagina({
        titulo: "Pedidos",
        sub: "Acompanhe a cozinha e lance pedidos para as comandas abertas. A tela atualiza sozinha.",
        acoes: `${botaoAtualizar()}<button class="btn primario" data-acao="pedido-novo">${ic("plus")} Novo pedido</button>`,
        corpo: `<div class="filtros">${pilulas}</div>${corpo}`,
    });
}

/* ---------- Montagem de pedido (novo ou adicionar itens) ---------- */
let carrinho = new Map(); // id_produto -> { q, obs }
let menuFiltro = { cat: "todos", busca: "" };
let pedidoEmEdicao = null;

async function abrirModalPedido({ pedido = null, numero = null } = {}) {
    const [produtos, comandas] = await Promise.all([carregarProdutos(), listarComandas()]);
    const abertas = comandas.filter((c) => c.status === 0);
    if (!pedido && !abertas.length) {
        modal({
            titulo: "Novo pedido",
            larg: 440,
            corpo: `<p class="texto-modal">Não há nenhuma comanda aberta. Abra uma comanda para um cliente primeiro.</p>`,
            rodape: `<button class="btn" data-acao="fechar-modal">Fechar</button><a class="btn primario" href="#comandas" data-acao="fechar-modal">Ir para Comandas</a>`,
        });
        return;
    }
    await nomesClientes(abertas.map((c) => c.id_cliente));
    carrinho = new Map();
    menuFiltro = { cat: "todos", busca: "" };
    pedidoEmEdicao = pedido;

    const cabecalho = pedido
        ? `<p class="texto-modal" style="margin-bottom:16px">Adicionando itens ao <strong>pedido ${pedido.id}</strong> (comanda ${numeroComanda(pedido.id_comanda)}).</p>`
        : `<div class="campo"><label for="selComanda">Comanda</label>
            <select id="selComanda">${abertas
                .map((c) => `<option value="${c.numero}" ${c.numero === numero ? "selected" : ""}>Comanda ${c.numero} — ${esc(cliente(c.id_cliente).nome)}</option>`)
                .join("")}</select></div>`;

    const cats = CATEGORIAS
        .map(([k, n]) => `<button class="pilula" data-acao="menu-cat" data-valor="${k}">${n}</button>`)
        .join("");

    modal({
        titulo: pedido ? "Adicionar itens" : "Novo pedido",
        larg: 640,
        corpo: `${cabecalho}
            <div class="filtros" style="margin-bottom:12px">
                <div class="busca"><i data-lucide="search"></i><input id="menuBusca" type="search" placeholder="Buscar no cardápio" autocomplete="off"></div>
                <button class="pilula ativo" data-acao="menu-cat" data-valor="todos">Todos</button>${cats}
            </div>
            <div class="menu-pedido" id="menuPedido"></div>
            <div class="total-barra"><span>Total dos itens</span><span id="carrinhoTotal">${moeda(0)}</span></div>
            <div class="erro-form" id="erroPedido"></div>
            <div class="modal-rodape">
                <button class="btn" data-acao="fechar-modal">Cancelar</button>
                <button class="btn primario" id="btnEnviarPedido" data-acao="pedido-enviar" disabled>${pedido ? "Adicionar ao pedido" : "Criar pedido"}</button>
            </div>`,
    });
    desenharMenu();
}

function desenharMenu() {
    const caixa = $("#menuPedido");
    if (!caixa) return;
    const termo = menuFiltro.busca.trim().toLowerCase();
    const lista = S.produtos.filter(
        (p) => p.disponivel && (menuFiltro.cat === "todos" || String(p.tipo) === menuFiltro.cat) && (!termo || p.nome.toLowerCase().includes(termo))
    );
    caixa.innerHTML = lista.length
        ? lista
              .map((p) => {
                  const item = carrinho.get(p.id);
                  return `<div class="opcao ${item ? "marcada" : ""}" data-linha="${p.id}">
                    <div class="opcao-linha">
                        <div class="info"><strong>${esc(p.nome)}</strong><small>${moeda(p.preco)} · ${NOME_TIPO_PRODUTO[p.tipo] || ""}</small></div>
                        <div class="passo">
                            <button type="button" data-acao="qtd" data-id="${p.id}" data-d="-1" aria-label="Menos um">−</button>
                            <b>${item ? item.q : 0}</b>
                            <button type="button" data-acao="qtd" data-id="${p.id}" data-d="1" aria-label="Mais um">+</button>
                        </div>
                    </div>
                    <input class="obs" data-obs="${p.id}" maxlength="255" placeholder="Observação (ex.: sem cebola)" value="${esc(item ? item.obs : "")}">
                </div>`;
              })
              .join("")
        : `<div class="vazio" style="border:0">Nenhum item disponível com esse filtro.</div>`;
    atualizarCarrinho();
}

function atualizarCarrinho() {
    let total = 0;
    let qtd = 0;
    carrinho.forEach((v, id) => {
        const p = produtoPorId(id);
        if (p) total += p.preco * v.q;
        qtd += v.q;
    });
    const t = $("#carrinhoTotal");
    if (t) t.textContent = moeda(total);
    const b = $("#btnEnviarPedido");
    if (b) b.disabled = qtd === 0;
}

async function enviarPedido() {
    const itens = [...carrinho].filter(([, v]) => v.q > 0);
    const erroBox = $("#erroPedido");
    erroBox.classList.remove("visivel");
    if (!itens.length) return;

    let id = pedidoEmEdicao ? pedidoEmEdicao.id : null;
    if (!id) {
        const numero = Number($("#selComanda").value);
        const novo = await api.post("/pedidos/", { numero_comanda: numero });
        id = novo.id;
    }
    for (const [idProduto, v] of itens) {
        try {
            await api.post(`/pedidos/${id}/itens`, { id_produto: idProduto, quantidade: v.q, observacao: v.obs.trim() || null });
        } catch (e) {
            if (e.status === 401) throw e;
            const p = produtoPorId(idProduto);
            erroBox.textContent = `O pedido ${id} foi criado, mas não deu para adicionar "${p ? p.nome : idProduto}": ${e.message}`;
            erroBox.classList.add("visivel");
            pedidoEmEdicao = { id };
            carrinho = new Map();
            desenharMenu();
            renderizar(false);
            return;
        }
    }
    fecharModal();
    aviso(pedidoEmEdicao ? "Itens adicionados ao pedido." : `Pedido ${id} criado.`, "ok");
    renderizar(false);
}

/* ---------- Comandas ---------- */
async function viewComandas() {
    const [comandas, pedidos] = await Promise.all([listarComandas(), api.get("/pedidos/listar"), carregarProdutos()]);
    await nomesClientes(comandas.filter((c) => c.status === 0).map((c) => c.id_cliente));
    const livres = comandas.filter((c) => c.status === 1).length;

    const tiles = comandas
        .map((c) => {
            if (c.status === 1) {
                return `<button class="comanda livre" data-acao="comanda-abrir-modal"><span class="num">${c.numero}</span><span class="sub">Livre</span></button>`;
            }
            const meus = pedidos.filter((p) => p.id_comanda === c.id && p.status !== 3);
            const abertos = meus.filter((p) => p.status <= 1).length;
            const total = meus.reduce((s, p) => s + p.total, 0);
            return `<button class="comanda ocupada" data-acao="comanda-ver" data-num="${c.numero}">
                <span class="num">${c.numero}</span>
                <span class="quem">${esc(cliente(c.id_cliente).nome)}</span>
                <span class="sub">${moeda(total)}${abertos ? ` · ${plural(abertos, "pedido em andamento", "pedidos em andamento")}` : ""}</span>
            </button>`;
        })
        .join("");

    return pagina({
        titulo: "Comandas",
        sub: "Cada comanda é um atendimento. Clique em uma comanda ocupada para ver o extrato, lançar pedidos ou fechá-la.",
        acoes: `${botaoAtualizar()}<button class="btn primario" data-acao="comanda-abrir-modal">${ic("plus")} Abrir comanda</button>`,
        corpo: `<div class="legenda"><span><i></i>${plural(comandas.length - livres, "ocupada", "ocupadas")}</span><span><i class="livre"></i>${plural(livres, "livre", "livres")}</span></div>
                <div class="comandas">${tiles}</div>`,
    });
}

async function modalAbrirComanda() {
    const [comandas, reservas, mesas] = await Promise.all([listarComandas(), api.get("/reservas/"), api.get("/mesas/")]);
    const proxima = comandas.find((c) => c.status === 1);
    if (!proxima) {
        aviso("Não há comandas livres no momento. Feche alguma comanda antes.", "aviso");
        return;
    }
    const comComanda = new Set(comandas.filter((c) => c.status === 0).map((c) => c.id_cliente));
    const agora = Date.now();
    const vistos = new Set();
    const candidatas = reservas
        .filter((r) => r.status === 1 && !comComanda.has(r.id_cliente))
        .sort((a, b) => Math.abs(new Date(a.data_reserva) - agora) - Math.abs(new Date(b.data_reserva) - agora))
        .filter((r) => (vistos.has(r.id_cliente) ? false : vistos.add(r.id_cliente)))
        .slice(0, 12);
    await nomesClientes(candidatas.map((r) => r.id_cliente));

    const lista = candidatas.length
        ? candidatas
              .map((r) => {
                  const mesa = mesas.find((m) => m.id === r.id_mesa);
                  const c = cliente(r.id_cliente);
                  return `<div class="linha-item"><div class="info"><strong>${esc(c.nome)}</strong>
                    <span>${c.contato ? esc(c.contato) + " · " : ""}Mesa ${mesa ? mesa.numero : r.id_mesa} · ${fmtDataHora(r.data_reserva)}</span></div>
                    <button class="btn pequeno primario" data-acao="comanda-abrir" data-cliente="${r.id_cliente}">Abrir</button></div>`;
              })
              .join("")
        : `<p class="texto-modal">Nenhum cliente com reserva ativa e sem comanda.</p>`;

    modal({
        titulo: "Abrir comanda",
        larg: 560,
        corpo: `<p class="texto-modal" style="margin-bottom:16px">O sistema usa automaticamente a primeira comanda livre: <strong>nº ${proxima.numero}</strong>. Escolha o cliente que acabou de chegar:</p>
            <div>${lista}</div>
            <form data-form="abrir-comanda-id" style="margin-top:20px;padding-top:16px;border-top:1px solid var(--linha)">
                <div class="erro-form"></div>
                <div class="campo"><label for="idCliente">Outro cliente (número de cadastro)</label>
                    <input id="idCliente" type="number" min="1" placeholder="Ex.: 12" required>
                    <small>O número aparece em Reservas, ao lado do nome do cliente.</small></div>
                <div class="modal-rodape"><button class="btn primario" type="submit">Abrir comanda</button></div>
            </form>`,
    });
}

async function abrirComandaPara(idCliente) {
    await nomesClientes([idCliente]);
    const r = await api.post("/comandas/abrir", { id_cliente: Number(idCliente) });
    fecharModal();
    aviso(`Comanda ${r.numero} aberta para ${cliente(Number(idCliente)).nome}.`, "ok");
    renderizar(false);
}

async function modalExtrato(numero) {
    const [ext, pedidos] = await Promise.all([api.get(`/comandas/${numero}/extrato`), api.get("/pedidos/listar"), listarComandas(), carregarProdutos()]);
    const comanda = S.comandas.find((c) => c.numero === numero);
    await nomesClientes([comanda.id_cliente]);
    const c = cliente(comanda.id_cliente);
    const datas = new Map(ext.pedidos.map((p) => [p.id, p.data_pedido]));
    const meus = pedidos.filter((p) => p.id_comanda === comanda.id).sort((a, b) => a.id - b.id);
    const emAndamento = meus.filter((p) => p.status <= 1).length;

    const blocos = meus.length
        ? meus
              .map((p) => {
                  const e = ETQ_PEDIDO[p.status];
                  return `<div class="extrato-pedido"><header><strong>Pedido ${p.id}${datas.get(p.id) ? ` · ${new Date(datas.get(p.id)).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : ""}</strong>
                    <span class="etiqueta ${e.c}">${e.t}</span></header>
                    <ul class="itens" style="padding:0">${itensHtml({ ...p, status: 9 })}</ul>
                    <div style="text-align:right;color:var(--suave)">${moeda(p.total)}</div></div>`;
              })
              .join("")
        : `<p class="texto-modal">Nenhum pedido nesta comanda ainda.</p>`;

    modal({
        titulo: `Comanda ${numero}`,
        larg: 600,
        corpo: `<p style="margin-bottom:14px"><strong>${esc(c.nome)}</strong>${c.contato ? `<br><span class="texto-modal">${esc(c.contato)}</span>` : ""}</p>
                ${blocos}
                <div class="extrato-total"><span>Total consumido</span><span>${moeda(ext.total_consumido)}</span></div>
                <p style="color:var(--suave);font-size:12.5px;margin-top:6px">Pedidos cancelados também aparecem na lista; confira o status antes de cobrar.</p>`,
        rodape: `<button class="btn" data-acao="pedido-novo" data-num="${numero}">${ic("plus")} Novo pedido</button>
                 <button class="btn perigo" data-acao="comanda-fechar" data-num="${numero}" data-abertos="${emAndamento}">Fechar comanda</button>`,
    });
}

/* ---------- Reservas ---------- */
async function viewReservas() {
    const [reservas, mesas] = await Promise.all([api.get("/reservas/"), api.get("/mesas/")]);
    const hoje = new Date();
    const por = {
        ativas: reservas.filter((r) => r.status === 1),
        hoje: reservas.filter((r) => r.status === 1 && mesmoDia(new Date(r.data_reserva), hoje)),
        canceladas: reservas.filter((r) => r.status === 0),
        todas: reservas,
    };
    const f = por[S.f.reservas] ? S.f.reservas : "ativas";
    const lista = [...por[f]].sort((a, b) => (f === "canceladas" || f === "todas" ? new Date(b.data_reserva) - new Date(a.data_reserva) : new Date(a.data_reserva) - new Date(b.data_reserva)));
    await nomesClientes(lista.map((r) => r.id_cliente));

    const pilulas = [["ativas", "Ativas"], ["hoje", "Hoje"], ["canceladas", "Canceladas"], ["todas", "Todas"]]
        .map(([k, n]) => `<button class="pilula ${k === f ? "ativo" : ""}" data-acao="filtro" data-grupo="reservas" data-valor="${k}">${n}<span class="n">${por[k].length}</span></button>`)
        .join("");

    const linhas = lista
        .map((r) => {
            const c = cliente(r.id_cliente);
            const mesa = mesas.find((m) => m.id === r.id_mesa);
            const ehHoje = mesmoDia(new Date(r.data_reserva), hoje);
            const ativa = r.status === 1;
            return `<tr>
                <td><strong>${esc(c.nome)}</strong><small>${c.contato ? esc(c.contato) + " · " : ""}cadastro nº ${r.id_cliente}</small></td>
                <td>Mesa ${mesa ? mesa.numero : r.id_mesa}</td>
                <td>${fmtDataHora(r.data_reserva)} ${ehHoje && ativa ? '<span class="etiqueta dourado">Hoje</span>' : ""}</td>
                <td><span class="etiqueta ${ativa ? "ok" : "off"}">${ativa ? "Ativa" : "Cancelada"}</span></td>
                <td class="acoes-celula">
                    ${ativa ? `<button class="btn pequeno" data-acao="comanda-abrir" data-cliente="${r.id_cliente}">Abrir comanda</button>
                    <button class="btn pequeno fantasma perigo-texto" data-acao="reserva-cancelar" data-id="${r.id}">Cancelar</button>` : ""}
                    ${S.admin ? `<button class="icone perigo" data-acao="reserva-excluir" data-id="${r.id}" title="Excluir definitivamente" aria-label="Excluir reserva">${ic("trash-2")}</button>` : ""}
                </td></tr>`;
        })
        .join("");

    return pagina({
        titulo: "Reservas",
        sub: "Quando o cliente chegar, use “Abrir comanda”. Reservas são feitas pelos próprios clientes no site.",
        acoes: botaoAtualizar(),
        corpo: `<div class="filtros">${pilulas}</div>${
            lista.length
                ? `<div class="tabela-wrap"><table><thead><tr><th>Cliente</th><th>Mesa</th><th>Data e hora</th><th>Situação</th><th></th></tr></thead><tbody>${linhas}</tbody></table></div>`
                : vazio("Nenhuma reserva aqui", "")
        }`,
    });
}

/* ---------- Cardápio ---------- */
async function viewCardapio() {
    await carregarProdutos();
    const { cat, busca } = S.f.cardapio;
    const termo = busca.trim().toLowerCase();
    const lista = S.produtos
        .filter((p) => (cat === "todos" || String(p.tipo) === cat) && (!termo || p.nome.toLowerCase().includes(termo)))
        .sort((a, b) => ORDEM_TIPO[a.tipo] - ORDEM_TIPO[b.tipo] || a.nome.localeCompare(b.nome));

    const pilulas = [["todos", "Todos"], ...CATEGORIAS]
        .map(([k, n]) => `<button class="pilula ${String(k) === cat ? "ativo" : ""}" data-acao="filtro-cardapio" data-valor="${k}">${n}</button>`)
        .join("");

    const cartoes = lista
        .map(
            (p) => `<article class="prato ${p.disponivel ? "" : "indisponivel"}">
            <img class="foto" src="${esc(p.imagem_url || FOTO_RESERVA)}" alt="" loading="lazy" onerror="this.onerror=null;this.src='${FOTO_RESERVA}'">
            <div class="prato-corpo">
                <h3><span>${esc(p.nome)}</span><span class="preco">${moeda(p.preco)}</span></h3>
                ${p.descricao ? `<p>${esc(p.descricao)}</p>` : ""}
                <span class="etiqueta off">${NOME_TIPO_PRODUTO[p.tipo] || "Outro"}</span>
            </div>
            <div class="prato-rodape">
                <button class="interruptor" role="switch" aria-checked="${p.disponivel}" data-acao="produto-alternar" data-id="${p.id}">
                    <span class="trilho"></span>${p.disponivel ? "Disponível" : "Indisponível"}</button>
                <button class="icone" data-acao="produto-form" data-id="${p.id}" title="Editar" aria-label="Editar ${esc(p.nome)}">${ic("pencil")}</button>
                ${S.admin ? `<button class="icone perigo" data-acao="produto-excluir" data-id="${p.id}" title="Excluir" aria-label="Excluir ${esc(p.nome)}">${ic("trash-2")}</button>` : ""}
            </div></article>`
        )
        .join("");

    return pagina({
        titulo: "Cardápio",
        sub: "Use o interruptor para tirar um prato do ar quando acabar o ingrediente — ele some do site na hora.",
        acoes: `<button class="btn primario" data-acao="produto-form">${ic("plus")} Novo item</button>`,
        corpo: `<div class="filtros"><div class="busca">${ic("search")}<input id="buscaCardapio" type="search" placeholder="Buscar item" value="${esc(busca)}" autocomplete="off"></div>${pilulas}</div>
                ${lista.length ? `<div class="grade">${cartoes}</div>` : vazio("Nenhum item encontrado", "Ajuste a busca ou cadastre um novo item.")}`,
    });
}

function modalProduto(id) {
    const p = id ? produtoPorId(Number(id)) : null;
    modal({
        titulo: p ? "Editar item" : "Novo item do cardápio",
        corpo: `<form data-form="produto" data-id="${p ? p.id : ""}">
            <div class="erro-form"></div>
            <div class="campo"><label for="pNome">Nome</label><input id="pNome" required maxlength="100" value="${esc(p ? p.nome : "")}"></div>
            <div class="campo"><label for="pDesc">Descrição</label><textarea id="pDesc" maxlength="255">${esc(p ? p.descricao || "" : "")}</textarea></div>
            <div class="campos-2">
                <div class="campo"><label for="pPreco">Preço (R$)</label><input id="pPreco" required inputmode="decimal" placeholder="0,00" value="${p ? String(p.preco).replace(".", ",") : ""}"></div>
                <div class="campo"><label for="pTipo">Categoria</label><select id="pTipo">${CATEGORIAS
                    .map(([k, n]) => `<option value="${k}" ${p && p.tipo == k ? "selected" : ""}>${n}</option>`)
                    .join("")}</select></div>
            </div>
            <div class="campo"><label for="pImg">Endereço da foto (opcional)</label><input id="pImg" type="url" maxlength="500" placeholder="https://…" value="${esc(p ? p.imagem_url || "" : "")}">
                <small>Cole o link de uma imagem da internet. Sem foto, o site mostra uma imagem padrão.</small></div>
            <div class="campo check"><input id="pDisp" type="checkbox" ${!p || p.disponivel ? "checked" : ""}><label for="pDisp">Disponível para pedidos</label></div>
            <div class="modal-rodape"><button class="btn" type="button" data-acao="fechar-modal">Cancelar</button><button class="btn primario" type="submit">Salvar</button></div>
        </form>`,
    });
}

/* ---------- Mesas ---------- */
async function viewMesas() {
    if (!S.f.mesaData) S.f.mesaData = agoraParaInput();
    const mesas = (await api.get(`/mesas/?data_reserva=${encodeURIComponent(S.f.mesaData + ":00")}`)).sort((a, b) => a.numero - b.numero);
    const reservadas = mesas.filter((m) => m.status === 0).length;
    const cards = mesas
        .map(
            (m) => `<div class="mesa ${m.status === 0 ? "reservada" : ""}">
            ${S.admin ? `<button class="icone perigo" data-acao="mesa-excluir" data-id="${m.id}" data-num="${m.numero}" title="Excluir mesa" aria-label="Excluir mesa ${m.numero}">${ic("trash-2")}</button>` : ""}
            <span class="num">${m.numero}</span><span class="lugares">${plural(m.capacidade, "lugar", "lugares")}</span>
            <span class="etiqueta ${m.status === 0 ? "aviso" : "ok"}">${m.status === 0 ? "Reservada" : "Livre"}</span></div>`
        )
        .join("");

    return pagina({
        titulo: "Mesas",
        sub: S.admin ? "Cadastre as mesas do salão e confira quais estão livres em qualquer dia e horário." : "Confira quais mesas estão livres em qualquer dia e horário. Só o administrador cadastra ou remove mesas.",
        acoes: S.admin ? `<button class="btn primario" data-acao="mesa-form">${ic("plus")} Nova mesa</button>` : "",
        corpo: `<div class="filtros"><div class="seletor-data"><label for="mesaData"><strong>Situação em</strong></label>
                <input id="mesaData" type="datetime-local" value="${esc(S.f.mesaData)}">
                <button class="btn pequeno" data-acao="mesa-agora">Agora</button></div>
                <span class="atualizado">${mesas.length ? `${plural(mesas.length - reservadas, "livre", "livres")} · ${plural(reservadas, "reservada", "reservadas")}` : ""}</span></div>
                ${mesas.length ? `<div class="mesas">${cards}</div>` : vazio("Nenhuma mesa cadastrada", S.admin ? "Clique em “Nova mesa” para começar." : "Peça a um administrador para cadastrar as mesas.")}`,
    });
}

/* ---------- Usuários (somente administrador) ---------- */
async function viewEquipe() {
    const usuarios = await api.get("/auth/usuarios");
    const f = S.f.usuarios;
    const equipe = usuarios.filter((u) => u.tipo > 0);
    const clientes = usuarios.filter((u) => u.tipo === 0);
    const lista = (f === "equipe" ? equipe : f === "clientes" ? clientes : usuarios).sort((a, b) => b.tipo - a.tipo || a.nome.localeCompare(b.nome));
    const pilulas = [["todos", "Todos", usuarios.length], ["equipe", "Equipe", equipe.length], ["clientes", "Clientes", clientes.length]]
        .map(([k, n, q]) => `<button class="pilula ${k === f ? "ativo" : ""}" data-acao="filtro" data-grupo="usuarios" data-valor="${k}">${n}<span class="n">${q}</span></button>`)
        .join("");
    const cor = { 0: "off", 1: "info", 2: "dourado" };
    const linhas = lista
        .map(
            (u) => `<tr><td><strong>${esc(u.nome)}</strong>${u.id === S.usuario.id ? ' <span class="etiqueta vinho">Você</span>' : ""}<small>${esc(u.email)}</small></td>
            <td><span class="etiqueta ${cor[u.tipo]}">${NOME_TIPO_USUARIO[u.tipo]}</span></td>
            <td><span class="etiqueta ${u.ativo ? "ok" : "off"}">${u.ativo ? "Ativo" : "Inativo"}</span></td>
            <td class="acoes-celula">${u.id === S.usuario.id ? "" : `<button class="icone perigo" data-acao="usuario-excluir" data-id="${u.id}" data-nome="${esc(u.nome)}" title="Excluir" aria-label="Excluir ${esc(u.nome)}">${ic("trash-2")}</button>`}</td></tr>`
        )
        .join("");

    return pagina({
        titulo: "Usuários",
        sub: "Crie contas para funcionários e outros administradores, e gerencie quem tem acesso ao sistema.",
        acoes: `<button class="btn primario" data-acao="usuario-form">${ic("user-plus")} Nova conta da equipe</button>`,
        corpo: `<div class="filtros">${pilulas}</div>${
            lista.length ? `<div class="tabela-wrap"><table><thead><tr><th>Nome</th><th>Tipo de conta</th><th>Situação</th><th></th></tr></thead><tbody>${linhas}</tbody></table></div>` : vazio("Nenhum usuário aqui", "")
        }`,
    });
}

/* ===================================================================== */
/* Ações (botões com data-acao)                                          */
/* ===================================================================== */
const ACOES = {
    "fechar-modal": () => fecharModal(),
    sair: () => logout(),
    atualizar: () => renderizar(false),

    filtro: ({ grupo, valor }) => {
        S.f[grupo] = valor;
        renderizar(false);
    },
    "filtro-cardapio": ({ valor }) => {
        S.f.cardapio.cat = valor;
        renderizar(false);
    },

    /* pedidos */
    "pedido-novo": ({ num }) => abrirModalPedido({ numero: num ? Number(num) : null }),
    "pedido-itens": async ({ id }) => {
        const p = (await api.get(`/pedidos/${id}`));
        await abrirModalPedido({ pedido: p });
    },
    "pedido-avancar": async ({ id, status }) => {
        await api.post(`/pedidos/${id}/${Number(status) === 0 ? "andamento" : "concluir"}`);
        aviso(Number(status) === 0 ? `Pedido ${id} em preparo.` : `Pedido ${id} concluído.`, "ok");
        renderizar(false);
    },
    "pedido-cancelar": async ({ id }) => {
        if (!(await confirmar({ titulo: "Cancelar pedido", texto: `Cancelar o pedido <strong>${id}</strong>? Ele ficará marcado como cancelado.`, rotulo: "Cancelar pedido", perigo: true }))) return;
        await api.post(`/pedidos/${id}/cancelar`);
        aviso(`Pedido ${id} cancelado.`, "ok");
        renderizar(false);
    },
    "pedido-excluir": async ({ id }) => {
        if (!(await confirmar({ titulo: "Excluir pedido", texto: `Excluir o pedido <strong>${id}</strong> de vez? Essa ação não pode ser desfeita.`, rotulo: "Excluir", perigo: true }))) return;
        await api.del(`/pedidos/${id}`);
        aviso(`Pedido ${id} excluído.`, "ok");
        renderizar(false);
    },
    "item-remover": async ({ id }) => {
        await api.del(`/pedidos/itens/${id}`);
        renderizar(false);
    },
    "pedido-enviar": () => enviarPedido().catch((e) => tratarErro(e, $("#modais .modal"))),
    qtd: ({ id, d }) => {
        const idp = Number(id);
        const atual = carrinho.get(idp) || { q: 0, obs: "" };
        atual.q = Math.max(0, Math.min(99, atual.q + Number(d)));
        if (atual.q === 0) carrinho.delete(idp);
        else carrinho.set(idp, atual);
        const linha = $(`[data-linha="${idp}"]`);
        if (linha) {
            $("b", linha).textContent = atual.q;
            linha.classList.toggle("marcada", atual.q > 0);
        }
        atualizarCarrinho();
    },
    "menu-cat": ({ valor }, el) => {
        menuFiltro.cat = valor;
        el.parentElement.querySelectorAll(".pilula").forEach((b) => b.classList.toggle("ativo", b === el));
        desenharMenu();
    },

    /* comandas */
    "comanda-abrir-modal": () => modalAbrirComanda(),
    "comanda-abrir": ({ cliente: id }) => abrirComandaPara(id),
    "comanda-ver": ({ num }) => modalExtrato(Number(num)),
    "comanda-fechar": async ({ num, abertos }) => {
        if (Number(abertos) > 0) {
            aviso(`Há ${plural(Number(abertos), "pedido novo ou em preparo", "pedidos novos ou em preparo")}. Conclua ou cancele antes de fechar a comanda.`, "aviso");
            return;
        }
        if (!(await confirmar({ titulo: `Fechar comanda ${num}`, texto: `A comanda <strong>${num}</strong> volta a ficar livre para o próximo cliente. As reservas desse cliente cujo horário já chegou também são encerradas.`, rotulo: "Fechar comanda", perigo: true }))) return;
        await api.post(`/comandas/${num}/fechar`);
        aviso(`Comanda ${num} liberada.`, "ok");
        renderizar(false);
    },

    /* reservas */
    "reserva-cancelar": async ({ id }) => {
        if (!(await confirmar({ titulo: "Cancelar reserva", texto: "Cancelar esta reserva? A mesa fica livre nesse horário.", rotulo: "Cancelar reserva", perigo: true }))) return;
        await api.post(`/reservas/cancelar/${id}`);
        aviso("Reserva cancelada.", "ok");
        renderizar(false);
    },
    "reserva-excluir": async ({ id }) => {
        if (!(await confirmar({ titulo: "Excluir reserva", texto: "Excluir esta reserva de vez? Essa ação não pode ser desfeita.", rotulo: "Excluir", perigo: true }))) return;
        await api.del(`/reservas/${id}`);
        aviso("Reserva excluída.", "ok");
        renderizar(false);
    },

    /* cardápio */
    "produto-form": ({ id }) => modalProduto(id),
    "produto-alternar": async ({ id }) => {
        const p = produtoPorId(Number(id));
        await api.put(`/produtos/${id}`, { nome: p.nome, preco: p.preco, tipo: p.tipo, descricao: p.descricao, imagem_url: p.imagem_url, disponivel: !p.disponivel });
        aviso(`${p.nome} agora está ${p.disponivel ? "indisponível" : "disponível"}.`, "ok");
        renderizar(false);
    },
    "produto-excluir": async ({ id }) => {
        const p = produtoPorId(Number(id));
        if (!(await confirmar({ titulo: "Excluir item", texto: `Excluir <strong>${esc(p.nome)}</strong> do cardápio? Se quiser só tirar do ar por um tempo, use o interruptor “Disponível”.`, rotulo: "Excluir", perigo: true }))) return;
        await api.del(`/produtos/${id}`);
        aviso("Item excluído.", "ok");
        renderizar(false);
    },

    /* mesas */
    "mesa-form": () =>
        modal({
            titulo: "Nova mesa",
            larg: 420,
            corpo: `<form data-form="mesa"><div class="erro-form"></div>
                <div class="campos-2">
                    <div class="campo"><label for="mNum">Número da mesa</label><input id="mNum" type="number" min="1" required></div>
                    <div class="campo"><label for="mCap">Lugares</label><input id="mCap" type="number" min="1" required></div>
                </div>
                <div class="modal-rodape"><button class="btn" type="button" data-acao="fechar-modal">Cancelar</button><button class="btn primario" type="submit">Cadastrar</button></div></form>`,
        }),
    "mesa-excluir": async ({ id, num }) => {
        if (!(await confirmar({ titulo: "Excluir mesa", texto: `Excluir a mesa <strong>${num}</strong>?`, rotulo: "Excluir", perigo: true }))) return;
        await api.del(`/mesas/${id}`);
        aviso(`Mesa ${num} excluída.`, "ok");
        renderizar(false);
    },
    "mesa-agora": () => {
        S.f.mesaData = agoraParaInput();
        renderizar(false);
    },

    /* usuários */
    "usuario-form": () =>
        modal({
            titulo: "Nova conta da equipe",
            larg: 480,
            corpo: `<form data-form="usuario"><div class="erro-form"></div>
                <div class="campo"><label for="uNome">Nome</label><input id="uNome" required maxlength="100"></div>
                <div class="campo"><label for="uEmail">E-mail</label><input id="uEmail" type="email" required maxlength="100"><small>Use um e-mail real: é por ele que a pessoa recupera a senha.</small></div>
                <div class="campo"><label for="uSenha">Senha inicial</label><input id="uSenha" type="password" minlength="6" required autocomplete="new-password"><small>Mínimo de 6 caracteres. Combine com a pessoa de trocar depois.</small></div>
                <div class="campo"><label for="uTipo">Tipo de conta</label><select id="uTipo">
                    <option value="1">Funcionário — opera o dia a dia, não exclui nada</option>
                    <option value="2">Administrador — acesso total</option></select></div>
                <div class="modal-rodape"><button class="btn" type="button" data-acao="fechar-modal">Cancelar</button><button class="btn primario" type="submit">Criar conta</button></div></form>`,
        }),
    "usuario-excluir": async ({ id, nome }) => {
        if (!(await confirmar({ titulo: "Excluir usuário", texto: `Excluir <strong>${esc(nome)}</strong>? Se for um cliente, as reservas e pedidos dele também serão apagados. Não dá para desfazer.`, rotulo: "Excluir", perigo: true }))) return;
        await api.del(`/auth/usuarios/${id}`);
        aviso("Usuário excluído.", "ok");
        renderizar(false);
    },
};

/* ---------- Formulários (submit) ---------- */
const FORMS = {
    "abrir-comanda-id": (f) => abrirComandaPara(Number($("#idCliente", f).value)),

    produto: async (f) => {
        const preco = parseFloat($("#pPreco", f).value.replace(/\./g, "").replace(",", ".").replace(/[^\d.]/g, ""));
        if (!(preco > 0)) throw new Error("Informe um preço maior que zero, por exemplo 29,90.");
        const corpo = {
            nome: $("#pNome", f).value.trim(),
            descricao: $("#pDesc", f).value.trim() || null,
            preco,
            tipo: Number($("#pTipo", f).value),
            imagem_url: $("#pImg", f).value.trim() || null,
            disponivel: $("#pDisp", f).checked,
        };
        const id = f.dataset.id;
        if (id) await api.put(`/produtos/${id}`, corpo);
        else await api.post("/produtos/", corpo);
        fecharModal();
        aviso(id ? "Item atualizado." : "Item adicionado ao cardápio.", "ok");
        renderizar(false);
    },

    mesa: async (f) => {
        await api.post("/mesas/", { numero: Number($("#mNum", f).value), capacidade: Number($("#mCap", f).value) });
        fecharModal();
        aviso("Mesa cadastrada.", "ok");
        renderizar(false);
    },

    usuario: async (f) => {
        await api.post("/auth/criar_funcionario", {
            nome: $("#uNome", f).value.trim(),
            email: $("#uEmail", f).value.trim(),
            senha: $("#uSenha", f).value,
            tipo: Number($("#uTipo", f).value),
        });
        fecharModal();
        aviso("Conta criada.", "ok");
        renderizar(false);
    },
};

/* ===================================================================== */
/* Navegação                                                             */
/* ===================================================================== */
const TELAS = {
    inicio: { titulo: "Início", icone: "layout-dashboard", render: viewInicio, auto: true },
    pedidos: { titulo: "Pedidos", icone: "clipboard-list", render: viewPedidos, auto: true, contador: true },
    comandas: { titulo: "Comandas", icone: "receipt", render: viewComandas, auto: true },
    reservas: { titulo: "Reservas", icone: "calendar-check", render: viewReservas },
    cardapio: { titulo: "Cardápio", icone: "utensils-crossed", render: viewCardapio },
    mesas: { titulo: "Mesas", icone: "armchair", render: viewMesas },
    equipe: { titulo: "Usuários", icone: "users", render: viewEquipe, admin: true },
};

function montarMenu() {
    $("#menu").innerHTML = Object.entries(TELAS)
        .filter(([, t]) => !t.admin || S.admin)
        .map(([k, t]) => `<a href="#${k}" data-tela="${k}">${ic(t.icone)}<span>${t.titulo}</span></a>`)
        .join("");
}

async function atualizarContadorPedidos() {
    try {
        const pedidos = await api.get("/pedidos/listar");
        const novos = pedidos.filter((p) => p.status === 0).length;
        const link = $('#menu a[data-tela="pedidos"]');
        if (!link) return;
        $(".contador", link)?.remove();
        if (novos) link.insertAdjacentHTML("beforeend", `<span class="contador" title="Pedidos novos">${novos}</span>`);
    } catch {
        /* contador é só um extra; ignora falhas */
    }
}

async function renderizar(mostrarEsqueleto = true) {
    clearInterval(S.timer);
    const nome = location.hash.slice(1) || "inicio";
    const tela = TELAS[nome];
    if (!tela || (tela.admin && !S.admin)) {
        location.hash = "inicio";
        return;
    }
    document.querySelectorAll("#menu a").forEach((a) => a.classList.toggle("ativo", a.dataset.tela === nome));
    document.title = `${tela.titulo} | Painel da equipe`;

    const main = $("#conteudo");
    const meu = ++S.tok;
    if (mostrarEsqueleto) {
        main.innerHTML = '<div class="esqueleto"><div></div><div></div><div></div></div>';
        window.scrollTo(0, 0);
    }
    try {
        const html = await tela.render();
        if (meu !== S.tok) return; // o usuário já foi para outra tela
        const rolagem = window.scrollY;
        main.innerHTML = html;
        if (!mostrarEsqueleto) window.scrollTo(0, rolagem);
        const hora = $("#horaAtualizado");
        if (hora) hora.textContent = `Atualizado às ${new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`;
        criarIconesSeDisponivel();
    } catch (err) {
        if (meu !== S.tok) return;
        if (err.status === 401) return sessaoExpirada();
        main.innerHTML = `<div class="vazio erro"><strong>Não foi possível carregar esta tela</strong>${esc(err.message)}<br><button class="btn" data-acao="atualizar">Tentar de novo</button></div>`;
        return;
    }

    if (tela.contador || nome === "inicio") atualizarContadorPedidos();
    if (tela.auto) {
        S.timer = setInterval(() => {
            if (document.hidden || $("#modais").children.length) return;
            renderizar(false);
        }, 20000);
    }
}

/* ---------- Eventos globais ---------- */
document.addEventListener("click", async (e) => {
    const el = e.target.closest("[data-acao]");
    if (!el || el.disabled) return;
    const fn = ACOES[el.dataset.acao];
    if (!fn) return;
    if (el.tagName !== "A") e.preventDefault();
    el.disabled = true;
    try {
        await fn(el.dataset, el);
    } catch (err) {
        tratarErro(err);
    } finally {
        el.disabled = false;
    }
});

document.addEventListener("submit", async (e) => {
    const f = e.target.closest("form[data-form]");
    if (!f) return;
    e.preventDefault();
    const botao = $("[type=submit]", f);
    $(".erro-form", f)?.classList.remove("visivel");
    botao.disabled = true;
    try {
        await FORMS[f.dataset.form](f);
    } catch (err) {
        tratarErro(err, f);
    } finally {
        botao.disabled = false;
    }
});

document.addEventListener("input", (e) => {
    const t = e.target;
    if (t.id === "menuBusca") {
        menuFiltro.busca = t.value;
        desenharMenu();
    } else if (t.dataset && t.dataset.obs) {
        const item = carrinho.get(Number(t.dataset.obs));
        if (item) item.obs = t.value;
    } else if (t.id === "buscaCardapio") {
        S.f.cardapio.busca = t.value;
        clearTimeout(S.buscaT);
        S.buscaT = setTimeout(async () => {
            await renderizar(false);
            const campo = $("#buscaCardapio");
            if (campo) {
                campo.focus();
                campo.setSelectionRange(campo.value.length, campo.value.length);
            }
        }, 250);
    }
});

document.addEventListener("change", (e) => {
    if (e.target.id === "mesaData" && e.target.value) {
        S.f.mesaData = e.target.value;
        renderizar(false);
    }
});

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && $("#modais").children.length) fecharModal();
});

window.addEventListener("hashchange", () => {
    fecharModal();
    renderizar(true);
});

/* ===================================================================== */
/* Inicialização                                                         */
/* ===================================================================== */
function mostrarFalhaInicial(msg) {
    $("#splash").innerHTML = `<div class="splash-caixa"><p>Não foi possível entrar no painel</p><small>${esc(msg)}</small>
        <button class="btn primario" onclick="location.reload()">Tentar de novo</button></div>`;
}

async function iniciar() {
    if (!estaLogado()) {
        location.href = "login.html?redirect=painel.html";
        return;
    }
    // O servidor gratuito "dorme" quando fica parado: avisa quem estiver esperando.
    const dica = setTimeout(() => {
        $("#splashDica").textContent = "O servidor está acordando. Na primeira vez isso pode levar cerca de um minuto.";
    }, 4000);

    try {
        S.usuario = await api.get("/auth/me");
    } catch (err) {
        clearTimeout(dica);
        if (err.status === 401) return sessaoExpirada();
        return mostrarFalhaInicial(err.message);
    }
    clearTimeout(dica);

    if (!S.usuario || typeof S.usuario.tipo !== "number") {
        return mostrarFalhaInicial("Resposta inesperada do servidor em " + API_BASE_URL + ".");
    }

    if (S.usuario.tipo === 0) {
        $("#splash").innerHTML = `<div class="splash-caixa"><p>Esta área é só para a equipe</p>
            <small>Sua conta é de cliente. Use o site para fazer reservas e pedidos.</small>
            <a class="btn primario" href="index.html">Ir para o site</a></div>`;
        return;
    }

    S.admin = S.usuario.tipo === 2;
    $("#usuarioNome").textContent = S.usuario.nome;
    $("#usuarioTipo").textContent = NOME_TIPO_USUARIO[S.usuario.tipo];
    $("#avatar").textContent = S.usuario.nome.trim().charAt(0).toUpperCase() || "?";
    montarMenu();
    $("#splash").remove();
    $("#app").hidden = false;
    criarIconesSeDisponivel();
    renderizar(true);
}

iniciar();
