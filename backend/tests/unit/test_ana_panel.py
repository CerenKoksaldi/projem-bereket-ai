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
    """Verify the weighted Bereket Skoru formula with known inputs.

    New algorithm (v2):
      finans    = min(100, nakit*0.7 + margin_score*0.3)  where margin_score=profit_margin*400
      operasyon = max(0, 100 - kritik*10)                 (floor removed)
      buyume    = min(100, (sepet/target)*50 + (siparis/target)*50)  sector-aware
      musteri   = max(0, rating_score*0.6 + (100-iade*8)*0.4)
    """

    # Sensible defaults for parameters not under test in each case
    _DEFAULTS: dict = dict(
        profit_margin=0.25,   # 25% margin → margin_score=100
        ortalama_rating=4.0,  # 4/5 → rating_score=80
        profile_id=1,
    )

    def _call(self, **kw):
        params = {**self._DEFAULTS, **kw}
        return _compute_bereket(**params)

    # ── Finans ────────────────────────────────────────────────────────────────

    def test_finans_skor_formula(self):
        """nakit=40, margin=0.25 → finans = 40*0.7 + 100*0.3 = 58."""
        result = self._call(
            nakit_omru_gun=40, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
        )
        assert result.finans == pytest.approx(58.0, abs=0.01)

    def test_finans_skor_cap(self):
        """finans_skor never exceeds 100 even with extreme inputs."""
        result = self._call(
            nakit_omru_gun=90, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=300.0, toplam_satis_adedi=100,
            profit_margin=1.0,
        )
        assert result.finans <= 100.0

    def test_finans_skor_zero_margin(self):
        """With 0% margin, finans = nakit*0.7 only (no margin contribution)."""
        result = self._call(
            nakit_omru_gun=50, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
            profit_margin=0.0,
        )
        assert result.finans == pytest.approx(35.0, abs=0.01)  # 50*0.7

    # ── Operasyon ─────────────────────────────────────────────────────────────

    def test_operasyon_skor_normal(self):
        """5 critical-stock products: 100 - 5*10 = 50."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=5, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
        )
        assert result.operasyon == 50.0

    def test_operasyon_skor_zero_floor(self):
        """10 critical-stock products: 100 - 100 = 0 (new hard floor is 0)."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=10, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
        )
        assert result.operasyon == 0.0

    def test_operasyon_old_floor_removed(self):
        """Old floor of 20 is gone — 12 critical products yields 0, not 20."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=12, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
        )
        assert result.operasyon == 0.0

    # ── Müşteri ───────────────────────────────────────────────────────────────

    def test_musteri_skor_with_rating(self):
        """rating=4.0, iade=0 → musteri = 80*0.6 + 100*0.4 = 88."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
            ortalama_rating=4.0,
        )
        assert result.musteri == pytest.approx(88.0, abs=0.01)

    def test_musteri_skor_old_floor_removed(self):
        """Old floor of 10 is gone — zero rating + high returns → musteri ≈ 0."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=0, iade_orani=12.5,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
            ortalama_rating=0.0,
        )
        assert result.musteri == pytest.approx(0.0, abs=0.01)

    # ── Büyüme ────────────────────────────────────────────────────────────────

    def test_buyume_skor_elektronik_target(self):
        """profile_id=2: basket_target=1500, order_target=60. 50% attainment → 50."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=750.0, toplam_satis_adedi=30,
            profile_id=2,
        )
        assert result.buyume == pytest.approx(50.0, abs=0.01)

    def test_buyume_skor_default_target(self):
        """profile_id=1: basket_target=150, order_target=20. Full attainment → 100."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
        )
        assert result.buyume == 100.0

    def test_buyume_skor_capped_at_100(self):
        """Very high basket + count should cap buyume_skor at 100."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=10_000.0, toplam_satis_adedi=10_000,
        )
        assert result.buyume == 100.0

    # ── Genel ─────────────────────────────────────────────────────────────────

    def test_genel_skor_weights(self):
        """Verify genel = 35%*finans + 30%*operasyon + 20%*musteri + 15%*buyume.

        Hand-computed with:
          nakit=40, margin=0.25 → finans = 40*0.7+100*0.3 = 58.0
          kritik=0              → operasyon = 100.0
          rating=5.0, iade=0    → musteri = 100*0.6+100*0.4 = 100.0
          sepet=150, siparis=20 → buyume = 100.0
          genel = 58*0.35 + 100*0.30 + 100*0.20 + 100*0.15 = 85.3
        """
        result = self._call(
            nakit_omru_gun=40, kritik_stok_sayisi=0, iade_orani=0.0,
            ortalama_sepet_tl=150.0, toplam_satis_adedi=20,
            profit_margin=0.25, ortalama_rating=5.0,
        )
        assert result.finans == pytest.approx(58.0, abs=0.01)
        assert result.operasyon == 100.0
        assert result.musteri == pytest.approx(100.0, abs=0.01)
        assert result.buyume == 100.0
        expected = 58.0 * 0.35 + 100.0 * 0.30 + 100.0 * 0.20 + 100.0 * 0.15
        assert result.genel == pytest.approx(expected, abs=0.01)

    def test_all_fields_present(self):
        """BereketSkoru has all five expected float fields."""
        result = self._call(
            nakit_omru_gun=30, kritik_stok_sayisi=3, iade_orani=4.0,
            ortalama_sepet_tl=120.0, toplam_satis_adedi=50,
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
