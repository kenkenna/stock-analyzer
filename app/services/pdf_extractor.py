import base64

import fitz  # pymupdf
from fastapi import HTTPException, UploadFile


MAX_PAGES = 10
RENDER_DPI = 150  # 品質とサイズのバランス


async def extract_from_pdf(file: UploadFile) -> tuple[str, list[str]]:
    """PDF からテキストと画像（base64）を抽出する。

    Returns:
        (extracted_text, list_of_base64_png_images)
    """
    content = await file.read()
    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"PDFの読み込みに失敗しました: {e}")

    texts: list[str] = []
    images_b64: list[str] = []
    page_count = min(len(doc), MAX_PAGES)

    mat = fitz.Matrix(RENDER_DPI / 72, RENDER_DPI / 72)

    for i in range(page_count):
        page = doc[i]

        text = page.get_text().strip()
        if text:
            texts.append(text)

        pix = page.get_pixmap(matrix=mat)
        img_bytes = pix.tobytes("png")
        images_b64.append(base64.b64encode(img_bytes).decode("utf-8"))

    doc.close()

    if not images_b64:
        raise HTTPException(status_code=422, detail="PDFからページを取得できませんでした")

    return "\n\n".join(texts), images_b64
