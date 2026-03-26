import torch
import easyocr
import os
from PIL import Image
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from config import TROCR_MODEL_PATH, DEVICE

# 1. Налаштування шляхів та пристрою
model_path = TROCR_MODEL_PATH
device = DEVICE

def recognize_handwriting(image_path):
    # 2. Завантаження моделей
    processor = TrOCRProcessor.from_pretrained(model_path)
    model = VisionEncoderDecoderModel.from_pretrained(model_path).to(device)
    reader = easyocr.Reader(["uk"], gpu=torch.cuda.is_available())
    
    def process_single_line_with_your_trocr(cropped_img):
        # Конвертуємо в RGB для моделі
        pixel_values = processor(
            images=cropped_img.convert("RGB"), return_tensors="pt"
        ).pixel_values.to(device)

        generated_ids = model.generate(
            pixel_values,
            max_length=64,
            num_beams=1,  # Використовуємо Beam Search (важливо!)
            early_stopping=False,
            no_repeat_ngram_size=0,
            length_penalty=1.0,  # Штраф за занадто короткі відповіді (було 2.0)
        )

        text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
        return str(text + "\n\n")

    # 1. Ініціалізація
    # Працюємо тільки як детектор
    reader = easyocr.Reader(["uk"], gpu=torch.cuda.is_available())
    output_folder = "cropped_full_width_lines"

    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    # 2. Відкриваємо фото
    original_img = Image.open(image_path).convert("RGB")
    orig_w, orig_h = original_img.size

    # 3. ДЕТЕКЦІЯ ОКРЕМИХ СЛІВ ( paragraph=False )
    # Це дозволить нам отримати координати кожного слова окремо
    raw_results = reader.readtext(image_path, paragraph=False)

    if not raw_results:
        print("Текст не знайдено.")
        exit()

    # 4. АЛГОРИТМ ГРУПУВАННЯ В РЯДКИ (Посилений)
    lines = []

    # Фільтруємо дрібне сміття (пунктирні лінії тощо)
    raw_results = [res for res in raw_results if (max([p[1] for p in res[0]]) - min([p[1] for p in res[0]])) > 10]

    # Сортуємо всі знайдені слова зверху вниз
    raw_results.sort(key=lambda x: x[0][0][1])

    if raw_results:
        # Початкові дані для першого слова
        first_word_y = [p[1] for p in raw_results[0][0]]
        curr_line_y_min = min(first_word_y)
        curr_line_y_max = max(first_word_y)
        
        # КРИТИЧНИЙ ПАРАМЕТР: 
        # Зменшуємо поріг до 5 пікселів. 
        # Якщо наступне слово нижче/вище більше ніж на 5 пікс - це новий рядок.
        y_overlap_ths = 5 

        for i in range(1, len(raw_results)):
            word_bbox = raw_results[i][0]
            w_y_min = min([p[1] for p in word_bbox])
            w_y_max = max([p[1] for p in word_bbox])
            
            # Перевіряємо, чи центр нового слова лежить в межах поточного рядка
            word_center_y = (w_y_min + w_y_max) / 2
            
            if curr_line_y_min - y_overlap_ths <= word_center_y <= curr_line_y_max + y_overlap_ths:
                # Додаємо до поточного рядка та оновлюємо його межі
                curr_line_y_min = min(curr_line_y_min, w_y_min)
                curr_line_y_max = max(curr_line_y_max, w_y_max)
            else:
                # Фіксуємо попередній рядок
                lines.append({'y_min': curr_line_y_min, 'y_max': curr_line_y_max})
                # Починаємо новий
                curr_line_y_min = w_y_min
                curr_line_y_max = w_y_max
                
        # Додаємо останній знайдений рядок
        lines.append({'y_min': curr_line_y_min, 'y_max': curr_line_y_max})

    # Видаляємо дублікати та надто тонкі смужки
    unique_lines = []
    for line in lines:
        if (line['y_max'] - line['y_min']) > 15: # Рядок має бути вищим за 15 пікс
            unique_lines.append(line)

    final_text = []

    # 5. НАРІЗАННЯ НА ВСЮ ШИРИНУ
    for i, line_coords in enumerate(unique_lines):
        y_min = line_coords['y_min']
        y_max = line_coords['y_max']
        
        # Додаємо padding по вертикалі
        pad_y = 10
        
        top = max(0, int(y_min - pad_y))
        bottom = min(orig_h, int(y_max + pad_y))
        
        # --- КРИТИЧНА ЗМІНА: left=0, right=orig_w ---
        left = 0
        right = orig_w
        
        # Вирізаємо смужку на всю ширину
        cropped_img = original_img.crop((left, top, right, bottom))
        
        # Збереження
        save_path = os.path.join(output_folder, f"full_width_line_{i}.jpg")
        cropped_img.save(save_path)
        
        # Виклик моделі
        line_text = process_single_line_with_your_trocr(cropped_img)
        final_text.append(line_text)

    return final_text