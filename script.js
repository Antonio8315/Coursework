const dropArea = document.getElementById("dropArea");
const imageInput = document.getElementById("imageInput");
const preview = document.getElementById("preview");
const form = document.getElementById("uploadForm");
const result = document.getElementById("result");
const clearBtn = document.getElementById("clearBtn");
const copyBtn = document.getElementById("copyBtn");

// Клік — відкриття вибору файлу
dropArea.addEventListener("click", () => imageInput.click());

// Вибір через input
imageInput.addEventListener("change", () => {
    if (imageInput.files.length > 0) {
        showPreview(imageInput.files[0]);
    }
});

// Drag & drop
dropArea.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropArea.classList.add("dragover");
});

dropArea.addEventListener("dragleave", () => {
    dropArea.classList.remove("dragover");
});

dropArea.addEventListener("drop", (e) => {
    e.preventDefault();
    dropArea.classList.remove("dragover");

    if (e.dataTransfer.files.length > 0) {
        const file = e.dataTransfer.files[0];

        const dt = new DataTransfer();
        dt.items.add(file);
        imageInput.files = dt.files;

        showPreview(file);
    }
});

// Показати превʼю
function showPreview(file) {
    const reader = new FileReader();
    reader.onload = () => {
        preview.src = reader.result;
        preview.style.display = "block";
        clearBtn.style.display = "inline-block";
    };
    reader.readAsDataURL(file);
}

// Видалити зображення
clearBtn.addEventListener("click", () => {
    preview.src = "";
    preview.style.display = "none";

    // Очищаємо input
    imageInput.value = "";

    // Очищаємо повідомлення
    result.textContent = "";
    // ховаємо кнопку копіювання
    copyBtn.style.display = "none";

    // Ховаємо кнопку
    clearBtn.style.display = "none";
});

// Обробка сабміту
form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (imageInput.files.length === 0) return;

    result.value = "Зачекайте, TrOCR аналізує рукопис (це може тривати до 2 хвилин на CPU)...";
    copyBtn.style.display = "none";

    const modelType = document.querySelector('input[name="model_type"]:checked').value;
    let formData = new FormData();
    formData.append("image", imageInput.files[0]);
    formData.append("model_type", modelType);

    // Створюємо контролер для скасування запиту через довгий час
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 18000000); 

    try {
        let response = await fetch("/upload", {
            method: "POST",
            body: formData,
            signal: controller.signal // Прив'язуємо сигнал до запиту
        });

        clearTimeout(timeoutId); // Якщо встигли — відміняємо таймер помилки
        let data = await response.json();
        result.value = data.text || "Текст не знайдено.";
        if (data.text) showCopyButton();

    } catch (error) {
        if (error.name === 'AbortError') {
            result.value = "Помилка: Час очікування вичерпано. Модель працює занадто повільно.";
        } else {
            result.value = "Помилка зв'язку з сервером.";
            console.error(error);
        }
    }
});

function showCopyButton() {
    copyBtn.style.display = "inline-block";
}

// Логіка копіювання
copyBtn.addEventListener("click", () => {
    const textToCopy = result.value; 
    if (!textToCopy) return;

    navigator.clipboard.writeText(textToCopy)
        .then(() => {
            const originalText = copyBtn.textContent;
            copyBtn.textContent = "Скопійовано! ✓";
            copyBtn.style.background = "#1e7e34";
            
            setTimeout(() => {
                copyBtn.textContent = originalText;
                copyBtn.style.background = "#28a745";
            }, 2000);
        });
    // Рядок result.value = ""; ВИДАЛЕНО, щоб текст не зникав після копіювання
});