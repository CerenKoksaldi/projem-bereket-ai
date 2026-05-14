"""Unit tests for Ana Panel — formula math and prompt builder.

These tests exercise pure Python logic; no DB or HTTP calls are made.
"""

from __future__ import annotations

import pytest

from app.ai.prompts.ana_panel_summary import build_prompt, period_to_label
from app.services.ana_panel import _compute_bereket


# ---------------------------------------------------------------------------
# Bereket Skoru math
# ---------------------------------------------------------------------------


class TestBereketSkorMath:
    """Verify the weighted Bereket Skoru formula with known inputs."""

    def test_finans_skor_capped_at_100(self):
        """nakit_omru_gun >= 67 should push finans_skor to exactly 100."""
        result = _compute_bereket(
            nakit_omru_gun=90,
            kritik_stok_sayisi=0,
            iade_orani=0.0,
            ortalama_sepet_tl=300.0,
            toplam_satis_adedi=100,
        )
        assert result.finans == 100.0

    def test_finans_skor_proportional(self):
        """nakit_omru_gun=30 → finans_skor = 30 * 1.5 = 45.0."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=0,
            iade_orani=0.0,
            ortalama_sepet_tl=150.0,
            toplam_satis_adedi=20,
        )
        assert result.finans == 45.0

    def test_operasyon_skor_floor_at_20(self):
        """With 12 critical-stock products: 100 - 12*7 = 16 → floored to 20."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=12,
            iade_orani=0.0,
            ortalama_sepet_tl=150.0,
            toplam_satis_adedi=20,
        )
        assert result.operasyon == 20.0

    def test_operasyon_skor_normal(self):
        """With 5 critical-stock products: 100 - 5*7 = 65."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=5,
            iade_orani=0.0,
            ortalama_sepet_tl=150.0,
            toplam_satis_adedi=20,
        )
        assert result.operasyon == 65.0

    def test_musteri_skor_floor_at_10(self):
        """With iade_orani=12.0: 100 - 12*8 = 4 → floored to 10."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=0,
            iade_orani=12.0,
            ortalama_sepet_tl=150.0,
            toplam_satis_adedi=20,
        )
        assert result.musteri == 10.0

    def test_musteri_skor_normal(self):
        """With iade_orani=5.0: 100 - 5*8 = 60."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=0,
            iade_orani=5.0,
            ortalama_sepet_tl=150.0,
            toplam_satis_adedi=20,
        )
        assert result.musteri == 60.0

    def test_buyume_skor_capped_at_100(self):
        """Very high basket + count should cap buyume_skor at 100."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=0,
            iade_orani=0.0,
            ortalama_sepet_tl=10_000.0,
            toplam_satis_adedi=10_000,
        )
        assert result.buyume == 100.0

    def test_genel_skor_weights(self):
        """Verify the genel skor matches the hand-calculated weighted sum."""
        # Use inputs that produce round sub-scores:
        #   finans    = min(100, 40*1.5) = 60.0
        #   operasyon = max(20, 100-0*7) = 100.0
        #   musteri   = max(10, 100-0*8) = 100.0
        #   buyume    = min(100, (150/150)*50 + (20/20)*50) = 100.0
        # genel = 60*0.35 + 100*0.30 + 100*0.20 + 100*0.15
        #       = 21 + 30 + 20 + 15 = 86.0
        result = _compute_bereket(
            nakit_omru_gun=40,
            kritik_stok_sayisi=0,
            iade_orani=0.0,
            ortalama_sepet_tl=150.0,
            toplam_satis_adedi=20,
        )
        assert result.finans == 60.0
        assert result.operasyon == 100.0
        assert result.musteri == 100.0
        assert result.buyume == 100.0
        assert result.genel == pytest.approx(86.0, abs=0.01)

    def test_all_fields_present(self):
        """BereketSkoru has all five expected fields."""
        result = _compute_bereket(
            nakit_omru_gun=30,
            kritik_stok_sayisi=3,
            iade_orani=4.0,
            ortalama_sepet_tl=120.0,
            toplam_satis_adedi=50,
        )
        for field in ("finans", "operasyon", "musteri", "buyume", "genel"):
            assert hasattr(result, field), f"Missing field: {field}"
            assert isinstance(getattr(result, field), float)


# ---------------------------------------------------------------------------
# Ana Panel prompt builder
# ---------------------------------------------------------------------------


class TestAnaPanelPromptBuild:
    """Verify that build_prompt embeds the numeric values correctly."""

    def _make_prompt(self, **kwargs) -> str:
        defaults = dict(
            ciro=12345.67,
            iade_orani=4.5,
            kritik_stok=3,
            nakit_omru=45,
            period_label="Son 30 Gün",
        )
        defaults.update(kwargs)
        return build_prompt(**defaults)

    def test_ciro_in_prompt(self):
        prompt = self._make_prompt(ciro=12345.67)
        assert "12,345.67" in prompt or "12.345,67" in prompt or "12345" in prompt

    def test_iade_orani_in_prompt(self):
        prompt = self._make_prompt(iade_orani=4.5)
        assert "4.5" in prompt

    def test_kritik_stok_in_prompt(self):
        prompt = self._make_prompt(kritik_stok=7)
        assert "7" in prompt

    def test_nakit_omru_in_prompt(self):
        prompt = self._make_prompt(nakit_omru=45)
        assert "45" in prompt

    def test_period_label_in_prompt(self):
        prompt = self._make_prompt(period_label="Son 7 Gün")
        assert "Son 7 Gün" in prompt

    def test_prompt_is_turkish(self):
        """Prompt must contain the Turkish language directive."""
        prompt = self._make_prompt()
        assert "Türkçe" in prompt

    def test_no_greeting(self):
        """Prompt must instruct the model NOT to greet."""
        prompt = self._make_prompt()
        assert "selamlama" in prompt

    def test_prompt_nonempty(self):
        prompt = self._make_prompt()
        assert len(prompt) > 100


# ---------------------------------------------------------------------------
# period_to_label helper
# ---------------------------------------------------------------------------


class TestPeriodToLabel:
    def test_7d(self):
        assert period_to_label("7d") == "Son 7 Gün"

    def test_30d(self):
        assert period_to_label("30d") == "Son 30 Gün"

    def test_all(self):
        assert period_to_label("all") == "Tüm Zamanlar"

    def test_unknown_falls_back(self):
        assert period_to_label("unknown") == "unknown"
