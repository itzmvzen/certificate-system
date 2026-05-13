import io
import zipfile
import re
from dataclasses import dataclass

import streamlit as st
from docx import Document
from PIL import Image, ImageDraw, ImageFont

import arabic_reshaper
from bidi.algorithm import get_display


# =========================
# تحميل القالب
# =========================
def load_template(file):
    return Image.open(file).convert("RGB")


# =========================
# تنظيف التاريخ
# =========================
def clean_date_text(text):
    text = str(text).strip()

    text = text.replace("حتى", "")
    text = text.replace("حتي", "")
    text = text.replace("من", "")

    text = re.sub(r"\s+", "", text)

    return text


# =========================
# استخراج البيانات من الوورد
# =========================
def extract_data_from_docx(docx_file):
    data = docx_file.read()
    doc = Document(io.BytesIO(data))

    results = []

    for table in doc.tables:
        if len(table.rows) < 2:
            continue

        headers = [cell.text.strip() for cell in table.rows[0].cells]

        name_col = None
        date_col = None

        for i, h in enumerate(headers):
            h_clean = h.replace(" ", "")

            if "الاسم" in h_clean:
                name_col = i

            if "تاريخ" in h_clean:
                date_col = i

        if name_col is not None:
            current_date = ""

            for row in table.rows[1:]:

                name = ""
                date = ""

                if name_col < len(row.cells):
                    name = row.cells[name_col].text.strip()

                if date_col is not None and date_col < len(row.cells):
                    date = row.cells[date_col].text.strip()

                if date:
                    current_date = clean_date_text(date)

                if name:
                    results.append((name, current_date))

    return results


# =========================
# تشكيل العربي
# =========================
def shape_arabic(text):
    text = str(text)

    reshaped = arabic_reshaper.reshape(text)

    return get_display(reshaped)


# =========================
# ضبط الخط
# =========================
def fit_font(draw, text, font_path, max_width, start_size):

    size = start_size

    while size > 10:

        font = ImageFont.truetype(font_path, size)

        bbox = draw.textbbox((0, 0), text, font=font)

        width = bbox[2] - bbox[0]

        if width <= max_width:
            return font

        size -= 2

    return ImageFont.truetype(font_path, 10)


@dataclass
class Placement:
    x: float
    y: float
    max_w: float


# =========================
# الرسم على الشهادة
# =========================
def draw_on_template(
    img,
    name,
    date,
    font_path,
    font_size,
    p_name,
    p_date,
    color
):
    img = img.copy()

    draw = ImageDraw.Draw(img)

    W, H = img.size

    # الاسم
    name = shape_arabic(name)

    x_name = int(W * p_name.x)
    y_name = int(H * p_name.y)

    max_w = int(W * p_name.max_w)

    font_name = fit_font(
        draw,
        name,
        font_path,
        max_w,
        font_size
    )

    draw.text(
        (x_name, y_name),
        name,
        font=font_name,
        fill=color,
        anchor="rm"
    )

    # التاريخ
    date = shape_arabic(date)

    x_date = int(W * p_date.x)
    y_date = int(H * p_date.y)

    font_date = ImageFont.truetype(
        font_path,
        int(font_size * 0.7)
    )

    draw.text(
        (x_date, y_date),
        date,
        font=font_date,
        fill=color,
        anchor="mm"
    )

    return img


# =========================
# ZIP JPG
# =========================
def make_zip_jpg(images):

    buf = io.BytesIO()

    with zipfile.ZipFile(buf, "w") as z:

        for filename, image in images:

            img_buf = io.BytesIO()

            image.save(img_buf, format="JPEG", quality=100)

            z.writestr(filename, img_buf.getvalue())

    return buf.getvalue()


# =========================
# واجهة الموقع
# =========================
st.set_page_config(layout="wide")

st.title("🔥 مولد الشهادات")

col1, col2 = st.columns(2)

with col1:

    template_file = st.file_uploader(
        "ارفع قالب الشهادة",
        type=["png", "jpg", "jpeg"]
    )

    names_file = st.file_uploader(
        "ارفع ملف الأسماء",
        type=["docx"]
    )

with col2:

    font_size = st.slider(
        "حجم الخط",
        20,
        200,
        70
    )

    st.markdown("### مكان الاسم")

    name_x = st.slider("X الاسم", 0.0, 1.0, 0.5)
    name_y = st.slider("Y الاسم", 0.0, 1.0, 0.4)
    name_w = st.slider("عرض الاسم", 0.1, 1.0, 0.5)

    st.markdown("### مكان التاريخ")

    date_x = st.slider("X التاريخ", 0.0, 1.0, 0.5)
    date_y = st.slider("Y التاريخ", 0.0, 1.0, 0.6)

    color = st.color_picker(
        "لون الخط",
        "#000000"
    )

p_name = Placement(name_x, name_y, name_w)
p_date = Placement(date_x, date_y, 0.4)

if template_file and names_file:

    try:

        template_img = load_template(template_file)

        data = extract_data_from_docx(names_file)

        st.success(f"عدد الأسماء: {len(data)}")

        idx = st.selectbox(
            "معاينة",
            range(len(data)),
            format_func=lambda i: data[i][0]
        )

        name, date = data[idx]

        preview = draw_on_template(
            template_img,
            name,
            date,
            "PT Bold Heading.ttf",
            font_size,
            p_name,
            p_date,
            color
        )

        st.image(preview)

        if st.button("توليد كل الشهادات JPG"):

            images = []

            for i, (n, d) in enumerate(data, 1):

                img = draw_on_template(
                    template_img,
                    n,
                    d,
                    "PT Bold Heading.ttf",
                    font_size,
                    p_name,
                    p_date,
                    color
                )

                safe_name = re.sub(
                    r'[\\/:*?"<>|]',
                    "",
                    n
                )

                images.append(
                    (f"{i:03d}_{safe_name}.jpg", img)
                )

            zip_data = make_zip_jpg(images)

            st.download_button(
                "تحميل ZIP",
                zip_data,
                "certificates.zip",
                mime="application/zip"
            )

    except Exception as e:

        st.error(f"حصل خطأ: {e}")

else:

    st.info("ارفع الملفات الأول")