"""PDF generation for pro-forma invoices and cargo labels.

Uses fpdf2 (FPDF2 library) — UTF-8 safe, no external font required for
basic Latin + Turkish characters when using DejaVu or built-in latin-1.

We use the built-in 'helvetica' font and encode Turkish special characters
(ğ,ü,ş,ı,ö,ç,İ,Ğ,Ü,Ş,Ö,Ç) via latin-1 transliteration so the PDF is
readable without font embedding.
"""

from __future__ import annotations

import datetime
from io import BytesIO

from barcode import Code128
from barcode.writer import ImageWriter
from fpdf import FPDF

# Turkish char → ASCII transliteration so Helvetica renders cleanly
_TR_TABLE = str.maketrans(
    "ğüşıöçĞÜŞİÖÇ",
    "gusiocGUSIOC",
)


def _tr(text: str) -> str:
    """Transliterate Turkish characters to ASCII for PDF rendering."""
    return text.translate(_TR_TABLE)


def _money(cents: int) -> str:
    return f"{cents / 100:,.2f} TL"


class _PDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 10, _tr("BereketAI - Huzur Atolyesi"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", size=9)
        self.cell(0, 5, "www.bereketai.demo", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Sayfa {self.page_no()}", align="C")


def generate_invoice(order: dict) -> bytes:
    """Generate a pro-forma invoice PDF. `order` matches OrderRead schema dict."""
    pdf = _PDF()
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, _tr("ON FATURA"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Meta info box
    pdf.set_font("Helvetica", size=10)
    pdf.set_fill_color(245, 245, 245)
    pdf.rect(10, pdf.get_y(), 190, 28, "F")
    y0 = pdf.get_y() + 4
    pdf.set_y(y0)
    pdf.set_x(14)
    pdf.cell(90, 6, _tr(f"Siparis No: {order['external_id']}"))
    pdf.cell(90, 6, _tr(f"Tarih: {order['order_date'][:10]}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(14)
    pdf.cell(90, 6, _tr(f"Musteri: {order['customer_email']}"))
    pdf.cell(90, 6, _tr(f"Durum: {order['status'].capitalize()}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(14)
    pdf.cell(90, 6, _tr(f"Sehir: {order.get('shipping_city') or '-'}"))
    pdf.cell(90, 6, _tr(f"Ilce: {order.get('shipping_district') or '-'}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Items table header
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(30, 30, 30)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(80, 8, _tr("  Urun"), fill=True)
    pdf.cell(25, 8, "Adet", align="C", fill=True)
    pdf.cell(40, 8, _tr("Birim Fiyat"), align="R", fill=True)
    pdf.cell(40, 8, "Toplam", align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)

    # Items
    pdf.set_font("Helvetica", size=10)
    fill = False
    for item in order.get("items", []):
        pdf.set_fill_color(248, 248, 248)
        pdf.cell(80, 7, _tr(f"  {item['product_name_snapshot'][:38]}"), fill=fill)
        pdf.cell(25, 7, str(item["quantity"]), align="C", fill=fill)
        pdf.cell(40, 7, _money(item["unit_price_cents"]), align="R", fill=fill)
        pdf.cell(40, 7, _money(item["subtotal_cents"]), align="R", fill=fill, new_x="LMARGIN", new_y="NEXT")
        fill = not fill

    pdf.ln(4)

    # Totals
    pdf.set_font("Helvetica", size=10)
    pdf.cell(145, 7, _tr("Ara Toplam:"), align="R")
    pdf.cell(40, 7, _money(order["subtotal_cents"]), align="R", new_x="LMARGIN", new_y="NEXT")
    if order.get("shipping_fee_cents", 0):
        pdf.cell(145, 7, _tr("Kargo:"), align="R")
        pdf.cell(40, 7, _money(order["shipping_fee_cents"]), align="R", new_x="LMARGIN", new_y="NEXT")
    if order.get("discount_amount_cents", 0):
        pdf.cell(145, 7, _tr("Indirim:"), align="R")
        pdf.cell(40, 7, f"-{_money(order['discount_amount_cents'])}", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(145, 8, "GENEL TOPLAM:", align="R")
    pdf.cell(40, 8, _money(order["total_cents"]), align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 5, _tr("Bu belge on fatura niteligindedir, resmi fatura degildir."), align="C")

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def _render_barcode_png(value: str) -> BytesIO:
    """Render a Code128 barcode as PNG. Returns BytesIO positioned at 0."""
    buf = BytesIO()
    code = Code128(value, writer=ImageWriter())
    code.write(
        buf,
        options={
            "module_height": 12.0,
            "module_width": 0.3,
            "write_text": False,
            "quiet_zone": 2.0,
        },
    )
    buf.seek(0)
    return buf


def generate_cargo_label(order: dict) -> bytes:
    """Generate a professional cargo label PDF (100x150mm portrait, single page).

    Layout:
    - Outer border + black title strip
    - GONDEREN / ALICI / SIPARIS sections separated by horizontal lines
    - Order number + cargo company in bold larger font
    - Real Code128 barcode at the bottom with human-readable ID below
    """
    pdf = FPDF(orientation="P", unit="mm", format=(100, 150))
    pdf.set_margins(4, 4, 4)
    pdf.add_page()
    pdf.set_auto_page_break(False)  # tek sayfa garantisi — taşma yasak

    # Dış çerçeve
    pdf.set_line_width(0.4)
    pdf.rect(2, 2, 96, 146)

    # Başlık şeridi
    pdf.set_fill_color(20, 20, 20)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_xy(2, 2)
    pdf.cell(96, 8, _tr("KARGO ETIKETI"), align="C", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.set_xy(4, 12)
    pdf.ln(1)

    # GÖNDEREN
    pdf.set_x(4)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(0, 4, _tr("GONDEREN"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(4)
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 4, _tr("Huzur Atolyesi"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(4)
    pdf.cell(0, 4, "info@huzuratolyesi.demo", new_x="LMARGIN", new_y="NEXT")

    # Yatay ayraç
    pdf.ln(1)
    pdf.line(6, pdf.get_y(), 94, pdf.get_y())
    pdf.ln(2)

    # ALICI (öne çıkar)
    pdf.set_x(4)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(0, 4, _tr("ALICI"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _tr(order["customer_email"]), new_x="LMARGIN", new_y="NEXT")
    city = _tr(order.get("shipping_city") or "")
    district = _tr(order.get("shipping_district") or "")
    if city or district:
        pdf.set_x(4)
        pdf.set_font("Helvetica", size=9)
        pdf.cell(0, 5, f"{district} / {city}".strip(" /"), new_x="LMARGIN", new_y="NEXT")

    # Yatay ayraç
    pdf.ln(1)
    pdf.line(6, pdf.get_y(), 94, pdf.get_y())
    pdf.ln(2)

    # SİPARİŞ + KARGO (yan yana)
    pdf.set_x(4)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(46, 4, _tr("SIPARIS NO"))
    pdf.cell(46, 4, _tr("KARGO FIRMASI"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(46, 6, _tr(order["external_id"]))
    pdf.cell(46, 6, _tr(order.get("cargo_company") or "-"), new_x="LMARGIN", new_y="NEXT")

    # Takip No (varsa)
    if order.get("tracking_number"):
        pdf.ln(1)
        pdf.set_x(4)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(0, 4, _tr("TAKIP NO"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(4)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 5, _tr(order["tracking_number"]), new_x="LMARGIN", new_y="NEXT")

    # Tarih
    pdf.set_x(4)
    pdf.set_font("Helvetica", size=7)
    pdf.cell(0, 4, _tr(f"Tarih: {datetime.date.today().isoformat()}"), new_x="LMARGIN", new_y="NEXT")

    # GERÇEK Code128 BARKOD (alt blok, sayfa altına sabitle)
    barcode_value = order["external_id"]
    barcode_buf = _render_barcode_png(barcode_value)

    # Barkod kutusu: sayfa altına sabit (y=118), genişlik 88mm, yükseklik 26mm
    box_x, box_y, box_w, box_h = 6, 118, 88, 26
    pdf.set_draw_color(0, 0, 0)
    pdf.set_line_width(0.3)
    pdf.rect(box_x, box_y, box_w, box_h)
    # Barkod görselini kutuya yerleştir (üst margin 2mm)
    pdf.image(barcode_buf, x=box_x + 2, y=box_y + 2, w=box_w - 4, h=18)
    # Barkod altına okunabilir ID
    pdf.set_xy(box_x, box_y + 21)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(box_w, 4, barcode_value, align="C")

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()
