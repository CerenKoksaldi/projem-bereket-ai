"""Üslup guard — tüm AI prompt'larının çıktısını esnaf dostu Türkçeye
kilitleyen ortak metin bloğu.

Her ``build_prompt(...)`` fonksiyonunun dönüş değerinin **başına**
``USLUP_GUARD + "\n\n"`` olarak eklenir. Sistem prompt'larında en
üste; kullanıcı/görev prompt'larında ise GÖREV bölümünden hemen
önce yerleştirilir.
"""

from __future__ import annotations

USLUP_GUARD = (
    "Çıktılar YALNIZCA pürüzsüz, profesyonel İstanbul Türkçesi ile yazılmalıdır. "
    "İngilizce kelimeler ('slightly', 'cannibalization', 'leverage', "
    "'insight', 'scaling', 'growth' vb.), plaza jargonu, atasözleri "
    "('bıçak kemiğe dayanmak', 'su testisini kıran' vb.) ve fazla "
    "şiirsel/edebi ifadeler KESİNLİKLE KULLANILMAZ. "
    "Uydurma, bozuk veya TDK'da bulunmayan kelimeler kesinlikle yasaktır — "
    "'tăngırmak', 'artırımlamak', 'büyütümlemek' gibi uydurma fiiller yerine "
    "yaygın kullanımdaki doğru karşılıkları kullan: "
    "'artırmak', 'büyütmek', 'geliştirmek', 'yükseltmek', 'güçlendirmek'. "
    "Sade, esnafın ve işletmecinin anlayacağı net iş dili kullan."
)
