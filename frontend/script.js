const slides = document.querySelectorAll(".slide");
const dots = document.querySelectorAll(".dot");
const prev = document.querySelector(".prev");
const next = document.querySelector(".next");

let currentSlide = 0;

function showSlide(index) {
    if (slides.length === 0) return;

    // Volta para o início
    if (index >= slides.length) {
        currentSlide = 0;
    }
    // Vai para o final
    else if (index < 0) {
        currentSlide = slides.length - 1;
    }
    else {
        currentSlide = index;
    }

    // Remove classe active
    slides.forEach(slide => slide.classList.remove("active"));
    dots.forEach(dot => dot.classList.remove("active"));

    // Adiciona classe active (o projeto atual não usa bolinhas indicadoras
    // em todas as páginas, por isso o "if" antes de mexer em dots[])
    slides[currentSlide].classList.add("active");
    if (dots[currentSlide]) {
        dots[currentSlide].classList.add("active");
    }
}

// Botão próximo (só existe em algumas páginas, por isso o "if")
if (next) {
    next.addEventListener("click", () => {
        showSlide(currentSlide + 1);
    });
}

// Botão anterior
if (prev) {
    prev.addEventListener("click", () => {
        showSlide(currentSlide - 1);
    });
}

// Clique nos indicadores
dots.forEach((dot, index) => {
    dot.addEventListener("click", () => {
        showSlide(index);
    });
});

// Troca automática a cada 5 segundos (só se houver slides na página)
if (slides.length > 0) {
    setInterval(() => {
        showSlide(currentSlide + 1);
    }, 5000);

    // Inicia o carrossel
    showSlide(currentSlide);
}