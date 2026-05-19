"""CSV veri içe aktarma endpoint'leri.

POST /api/v1/import/upload
    Multipart file upload. `source` query param verilmezse CSV başlıklarından
    format otomatik algılanır.

    Desteklenen formatlar:
        trendyol_products   — Trendyol Ürün Listesi CSV
        trendyol_orders     — Trendyol Sipariş Listesi CSV
        hepsiburada_products — Hepsiburada Ürün Listesi CSV
        hepsiburada_orders  — Hepsiburada Sipariş Listesi CSV

GET /api/v1/import/sources
    Desteklenen kaynak listesini döner (frontend için).
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.data_import import ImportResult, ImportSource
from app.services.active_profile import CurrentProfileId
from app.services.importers import ALL_IMPORTERS

log = structlog.get_logger()

router = APIRouter(prefix="/import", tags=["import"])

# source → importer instance (singleton, stateless)
_IMPORTER_MAP = {cls.SOURCE: cls() for cls in ALL_IMPORTERS}


@router.get("/sources")
async def list_sources() -> list[dict]:
    """Desteklenen CSV formatlarını döner."""
    return [
        {"source": "trendyol_products", "label": "Trendyol — Ürün Listesi"},
        {"source": "trendyol_orders", "label": "Trendyol — Sipariş Listesi"},
        {"source": "hepsiburada_products", "label": "Hepsiburada — Ürün Listesi"},
        {"source": "hepsiburada_orders", "label": "Hepsiburada — Sipariş Listesi"},
    ]


@router.post("/upload", response_model=ImportResult)
async def upload_csv(
    file: UploadFile,
    profile_id: CurrentProfileId,
    source: ImportSource | None = None,
    db: AsyncSession = Depends(get_db),
) -> ImportResult:
    """CSV dosyasını yükle, parse et ve veritabanına aktar.

    `source` belirtilmezse CSV başlıklarından format otomatik algılanır.
    Sonuç: kaç satır işlendi, kaçı atlandı, hangi hataların oluştuğu.
    """
    if not file.filename or not file.filename.lower().endswith((".csv", ".txt", ".xlsx")):
        raise HTTPException(status_code=400, detail="Yalnızca .csv veya .txt dosyaları desteklenir.")

    raw_bytes = await file.read()
    # Try UTF-8-BOM first (Turkish Excel export), then cp1254 (Windows Turkish)
    for encoding in ("utf-8-sig", "utf-8", "cp1254", "latin-1"):
        try:
            content = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(status_code=400, detail="Dosya kodlaması okunamadı. UTF-8 veya Windows-1254 bekleniyor.")

    # Select importer
    if source is not None:
        importer = _IMPORTER_MAP.get(source)
        if importer is None:
            raise HTTPException(status_code=400, detail=f"Bilinmeyen kaynak: {source}")
    else:
        # Auto-detect from headers
        from app.services.importers.base import BaseCSVImporter  # noqa: PLC0415
        headers, _ = BaseCSVImporter._read_csv(content)
        importer = next(
            (imp for imp in _IMPORTER_MAP.values() if imp.detect(headers)),
            None,
        )
        if importer is None:
            raise HTTPException(
                status_code=422,
                detail=(
                    "CSV formatı tanınamadı. "
                    "'source' parametresiyle formatı manuel belirtin veya "
                    "desteklenen bir Trendyol/Hepsiburada dışa aktarma dosyası yükleyin."
                ),
            )

    log.info(
        "import.upload.start",
        filename=file.filename,
        source=importer.SOURCE,
        profile_id=profile_id,
        size_bytes=len(raw_bytes),
    )

    result = await importer.run(content, db, profile_id)
    await db.commit()

    log.info(
        "import.upload.done",
        source=result.source,
        rows_total=result.rows_total,
        rows_ok=result.rows_ok,
        rows_skipped=result.rows_skipped,
        errors=len(result.errors),
    )
    return result
