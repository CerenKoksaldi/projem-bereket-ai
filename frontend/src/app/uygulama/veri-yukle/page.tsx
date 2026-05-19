import { CsvDropzone } from "@/components/features/import/csv-dropzone";

export default function VeriYuklePage() {
  return (
    <div className="p-6 max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Veri İçe Aktar</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Pazaryerlerinden (Trendyol, Hepsiburada vb.) indirdiğiniz .csv uzantılı
          sipariş veya ürün listelerinizi buraya yükleyebilirsiniz.
        </p>
      </div>
      <CsvDropzone />
    </div>
  );
}
