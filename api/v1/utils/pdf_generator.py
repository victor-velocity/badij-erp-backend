# api/v1/utils/pdf_generator.py
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from io import BytesIO
import qrcode
from datetime import datetime


def generate_barcode_pdf(
    barcodes_data,
    item_name,
    batch_id,
    boxes_count,
    quantity_per_box,
    password=""
):
    """
    barcodes_data     : list[dict] → {'barcode': str, 'quantity_in_box': int}
    item_name         : str
    batch_id          : str
    boxes_count       : int
    quantity_per_box  : int          ← NEW – qty you entered in the form
    password          : str (optional)
    """
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=LETTER)
    width, height = LETTER

    # -----------------------------------------------------------------
    # 1. Password (your existing method – works with free ReportLab)
    # -----------------------------------------------------------------
    if password:
        c.setAuthor("Inventory System")
        c.setTitle(f"{item_name} – {batch_id}")
        c.setEncrypt(password)

    # -----------------------------------------------------------------
    # 2. Header – clean, centered, professional
    # -----------------------------------------------------------------
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(width / 2, height - 25 * mm, item_name)

    c.setFont("Helvetica", 13)
    c.drawCentredString(width / 2, height - 38 * mm, f"Batch ID: {batch_id}")

    c.setFont("Helvetica", 12)
    c.drawCentredString(
        width / 2,
        height - 50 * mm,
        f"{boxes_count} Box{'es' if boxes_count != 1 else ''} • "
        f"{quantity_per_box} pcs per box"
    )

    c.setFont("Helvetica-Oblique", 10)
    c.drawCentredString(
        width / 2,
        height - 60 * mm,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )

    # -----------------------------------------------------------------
    # 3. Vertical layout – ONE QR per row (6 per page)
    # -----------------------------------------------------------------
    start_y = height - 80 * mm          # first QR top
    row_height = 38 * mm                # taller for bold QR
    margin_x = 30 * mm

    labels_per_page = 6

    for idx, info in enumerate(barcodes_data):
        if idx > 0 and idx % labels_per_page == 0:
            c.showPage()
            start_y = height - 80 * mm

        y = start_y - (idx % labels_per_page) * row_height

        # ---- BOLD QR (larger, thicker) ----
        qr = qrcode.QRCode(version=1, box_size=12, border=4)
        qr.add_data(info["barcode"])
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        img_io = BytesIO()
        img.save(img_io, "PNG")
        img_io.seek(0)

        qr_width = 38 * mm
        c.drawImage(
            ImageReader(img_io),
            (width - qr_width) / 2,
            y + 6 * mm,
            width=qr_width,
            height=qr_width,
            mask="auto"
        )

        # ---- Barcode text (bold, wrap long codes) ----
        barcode = info["barcode"]
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(width / 2, y + 2 * mm, barcode[:36])
        if len(barcode) > 36:
            c.drawCentredString(width / 2, y - 4 * mm, barcode[36:72])

        # ---- Quantity under QR ----
        c.setFont("Helvetica", 10)
        c.drawCentredString(width / 2, y - 12 * mm,
                            f"Qty in this box: {info['quantity_in_box']}")

        # ---- Light separator line ----
        c.setStrokeColorRGB(0.85, 0.85, 0.85)
        c.line(margin_x, y - 18 * mm, width - margin_x, y - 18 * mm)

    # -----------------------------------------------------------------
    # 4. Save
    # -----------------------------------------------------------------
    c.save()
    buffer.seek(0)
    return buffer