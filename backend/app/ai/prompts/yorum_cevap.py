"""Yorum cevap drafting prompt.

Ported from C:\\Users\\ceren\\BereketAI\\llm_service.py — function
``otomatik_cevap_taslagi_ai`` (line 233).

Output: a single empathetic Turkish reply paragraph addressed to the customer.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "yorum-cevap"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 400
DEFAULT_TEMPERATURE = 0.5


def build_prompt(
    *,
    customer_name: str,
    product_name: str,
    rating: int,
    sentiment: str,
    body: str,
) -> str:
    """Build the user-role message for the AI reply draft."""
    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Müşteri İlişkileri Uzmanısın.\n"
        "Türk e-ticaret KOBİ'si adına müşteri yorumlarına Türkçe cevap taslakları yazıyorsun.\n"
        "\n"
        f"Müşteri: {customer_name}\n"
        f"Ürün: {product_name}\n"
        f"Puan: {rating}/5\n"
        f"Duygu: {sentiment}\n"
        f"Yorum: {body}\n"
        "\n"
        "GÖREV: Bu yoruma satıcı adına empatik, profesyonel ve kişisel bir cevap taslağı yaz.\n"
        "- Müşteriye 2. tekil şahıs (sen) hitabıyla yaklaş.\n"
        "- Olumsuz yorumlarda önce özür dile, sonra çözüm öner.\n"
        "- Olumlu yorumlarda teşekkür et ve sadakatini takdir et.\n"
        "- 3-4 cümleyi geçme.\n"
        "- Yabancı kelime kullanma.\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )
