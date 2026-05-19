"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { X, Sparkles, CheckCircle2, Loader2, ChevronLeft } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  api,
  type CategoryFieldDef,
  type CategoryRead,
  type ListingGenerateRequest,
  type ProductCreateRequest,
} from "@/lib/api/client";
import { useListingGenerator } from "@/hooks/use-listing-generator-stream";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Props {
  open: boolean;
  onClose: () => void;
}

type Step = 1 | 2;

// Faz 3: Kategori listesi artık API'den geliyor. Boş yüklenirken bu fallback
// kullanılır, böylece form mount edildiğinde "Kategori" select doluyken
// hata vermez.
const FALLBACK_CATEGORIES = ["Mum", "Sabun", "Diffüzör", "Hediyelik Set"] as const;

// ─── Shared input class ───────────────────────────────────────────────────────

const inputCls = cn(
  "w-full rounded-md border border-border bg-background px-3 py-2 text-sm",
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
  "disabled:opacity-50 disabled:cursor-not-allowed",
  "placeholder:text-muted-foreground",
);

// ─── Step 1 — Feature form ────────────────────────────────────────────────────

const TONES = [
  "Lüks & Premium",
  "Samimi & İçten",
  "Eğlenceli",
  "Minimalist",
] as const;

interface Step1State {
  category: string;
  materialsRaw: string; // comma-separated raw input
  weight_grams: string;
  // Faz 3: Category-specific fields are now dynamic, keyed by field.key from schema_definition.
  attributeValues: Record<string, string>;
  is_vegan: boolean;
  is_handmade: boolean;
  target_audience: string;
  tone_of_voice: string;
  unit_cost_tl: string;
}

const DEFAULT_STEP1: Step1State = {
  category: "Mum",
  materialsRaw: "",
  weight_grams: "",
  attributeValues: {},
  is_vegan: false,
  is_handmade: true,
  target_audience: "",
  tone_of_voice: "Samimi & İçten",
  unit_cost_tl: "",
};

function buildGenerateRequest(
  s: Step1State,
  categoryFields: CategoryFieldDef[],
): ListingGenerateRequest {
  const materials = s.materialsRaw
    .split(",")
    .map((m) => m.trim())
    .filter((m) => m.length > 0);

  // Faz 3: attributes dict built dynamically from schema_definition fields.
  const attributes: Record<string, unknown> = {};
  for (const field of categoryFields) {
    const raw = (s.attributeValues[field.key] ?? "").trim();
    if (!raw) continue;
    if (field.type === "int") {
      const n = parseInt(raw, 10);
      if (!isNaN(n)) attributes[field.key] = n;
    } else {
      attributes[field.key] = raw;
    }
  }

  return {
    category: s.category,
    attributes,
    materials,
    weight_grams: s.weight_grams ? parseInt(s.weight_grams, 10) : undefined,
    is_vegan: s.is_vegan,
    is_handmade: s.is_handmade,
    target_audience: s.target_audience.trim() || undefined,
    tone_of_voice: s.tone_of_voice,
  };
}

function isPremiumAudience(audience: string, tone: string): boolean {
  const a = audience.toLowerCase();
  return (
    tone === "Lüks & Premium" ||
    a.includes("premium") ||
    a.includes("lüks") ||
    a.includes("luks")
  );
}

function computeSuggestedPrice(s: Step1State): string {
  const cost = parseFloat(s.unit_cost_tl);
  if (isNaN(cost) || cost <= 0) return "";
  const multiplier = isPremiumAudience(s.target_audience, s.tone_of_voice) ? 3 : 2;
  return (cost * multiplier).toFixed(2);
}

function labelCls() {
  return "block text-xs font-medium text-muted-foreground mb-1";
}

interface Step1FormProps {
  state: Step1State;
  onChange: (next: Step1State) => void;
  onSubmit: () => void;
  categories: string[];
  categoryFields: CategoryFieldDef[];
}

function Step1Form({ state, onChange, onSubmit, categories, categoryFields }: Step1FormProps) {
  const set = <K extends keyof Step1State>(k: K, v: Step1State[K]) =>
    onChange({ ...state, [k]: v });

  const setAttr = (key: string, val: string) =>
    onChange({ ...state, attributeValues: { ...state.attributeValues, [key]: val } });

  // Reset dynamic attribute values when category changes.
  const handleCategoryChange = (newCat: string) =>
    onChange({ ...state, category: newCat, attributeValues: {} });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    onSubmit();
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* Kategori + Pazarlama Dili (yan yana) */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label htmlFor="wiz-category" className={labelCls()}>
            Kategori *
          </label>
          <select
            id="wiz-category"
            value={state.category}
            onChange={(e) => handleCategoryChange(e.target.value)}
            className={inputCls}
            required
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="wiz-tone" className={labelCls()}>
            Pazarlama Dili (Ses Tonu)
          </label>
          <select
            id="wiz-tone"
            value={state.tone_of_voice}
            onChange={(e) => set("tone_of_voice", e.target.value)}
            className={inputCls}
          >
            {TONES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Dynamic category-specific attribute fields (Faz 3: from schema_definition) */}
      {categoryFields.map((field) => (
        <div key={field.key}>
          <label htmlFor={`wiz-attr-${field.key}`} className={labelCls()}>
            {field.label}{" "}
            <span className="text-muted-foreground/60">(isteğe bağlı)</span>
          </label>
          {field.type === "select" ? (
            <select
              id={`wiz-attr-${field.key}`}
              value={state.attributeValues[field.key] ?? ""}
              onChange={(e) => setAttr(field.key, e.target.value)}
              className={inputCls}
            >
              <option value="">Seçiniz</option>
              {(field.options ?? []).map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          ) : field.type === "textarea" ? (
            <textarea
              id={`wiz-attr-${field.key}`}
              rows={2}
              value={state.attributeValues[field.key] ?? ""}
              onChange={(e) => setAttr(field.key, e.target.value)}
              placeholder={field.placeholder ?? ""}
              className={cn(inputCls, "resize-none")}
            />
          ) : (
            <input
              id={`wiz-attr-${field.key}`}
              type={field.type === "int" ? "number" : "text"}
              min={field.type === "int" ? 0 : undefined}
              value={state.attributeValues[field.key] ?? ""}
              onChange={(e) => setAttr(field.key, e.target.value)}
              placeholder={field.placeholder ?? ""}
              className={inputCls}
            />
          )}
        </div>
      ))}

      {/* Malzemeler */}
      <div>
        <label htmlFor="wiz-materials" className={labelCls()}>
          Malzemeler{" "}
          <span className="text-muted-foreground/60">(virgülle ayırın)</span>
        </label>
        <input
          id="wiz-materials"
          type="text"
          value={state.materialsRaw}
          onChange={(e) => set("materialsRaw", e.target.value)}
          placeholder="Örn: Soya mumu, Pamuk fitil, Esansiyel yağ"
          className={inputCls}
        />
        {state.materialsRaw && (
          <div className="mt-1.5 flex flex-wrap gap-1">
            {state.materialsRaw
              .split(",")
              .map((m) => m.trim())
              .filter((m) => m.length > 0)
              .map((m) => (
                <span
                  key={m}
                  className="rounded-full bg-muted px-2 py-0.5 text-xs text-foreground"
                >
                  {m}
                </span>
              ))}
          </div>
        )}
      </div>

      {/* Ağırlık */}
      <div>
        <label htmlFor="wiz-weight" className={labelCls()}>
          Ağırlık (g) <span className="text-muted-foreground/60">(isteğe bağlı)</span>
        </label>
        <input
          id="wiz-weight"
          type="number"
          min={0}
          value={state.weight_grams}
          onChange={(e) => set("weight_grams", e.target.value)}
          placeholder="180"
          className={inputCls}
        />
      </div>

      {/* Vegan + El Yapımı */}
      <div className="flex flex-wrap gap-6">
        <label className="flex cursor-pointer items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={state.is_vegan}
            onChange={(e) => set("is_vegan", e.target.checked)}
            className="h-4 w-4 rounded border-border"
          />
          Vegan
        </label>
        <label className="flex cursor-pointer items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={state.is_handmade}
            onChange={(e) => set("is_handmade", e.target.checked)}
            className="h-4 w-4 rounded border-border"
          />
          El Yapımı
        </label>
      </div>

      {/* Hedef Kitle + Birim Maliyet */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label htmlFor="wiz-audience" className={labelCls()}>
            Hedef Kitle <span className="text-muted-foreground/60">(isteğe bağlı)</span>
          </label>
          <input
            id="wiz-audience"
            type="text"
            value={state.target_audience}
            onChange={(e) => set("target_audience", e.target.value)}
            placeholder="Örn: Genç anneler, Premium müşteriler"
            className={inputCls}
          />
        </div>
        <div>
          <label htmlFor="wiz-cost" className={labelCls()}>
            Birim Maliyet (TL){" "}
            <span className="text-muted-foreground/60">(fiyat önerisi için)</span>
          </label>
          <input
            id="wiz-cost"
            type="number"
            min={0}
            step="0.01"
            value={state.unit_cost_tl}
            onChange={(e) => set("unit_cost_tl", e.target.value)}
            placeholder="65.00"
            className={inputCls}
          />
        </div>
      </div>

      <button
        type="submit"
        className={cn(
          "mt-2 w-full rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground",
          "hover:bg-primary/90 active:bg-primary/80 transition",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          "inline-flex items-center justify-center gap-2",
        )}
      >
        <Sparkles className="h-4 w-4" />
        AI ile Üret
      </button>
    </form>
  );
}

// ─── Step 2 — AI generation + confirmation ────────────────────────────────────

interface Step2State {
  name: string;
  short_description: string;
  long_description: string;
  seo_keywords: string[];
  // User-entry fields
  code: string;
  price_tl: string;
  cost_tl: string;
  stock_quantity: string;
}

function generateCode(category: string): string {
  const prefix = category.slice(0, 3).toUpperCase();
  return `${prefix}-${Date.now()}`;
}

interface Step2Props {
  formInput: ListingGenerateRequest;
  suggestedPrice: string;
  suggestedCost: string;
  isPremium: boolean;
  onBack: () => void;
  onSaved: () => void;
}

function Step2Content({
  formInput,
  suggestedPrice,
  suggestedCost,
  isPremium,
  onBack,
  onSaved,
}: Step2Props) {
  const { parsed, isStreaming, error, generate, reset } = useListingGenerator();
  const queryClient = useQueryClient();

  const startedRef = useRef(false);

  // Track local edits to the generated fields
  const [localName, setLocalName] = useState("");
  const [localShort, setLocalShort] = useState("");
  const [localLong, setLocalLong] = useState("");
  // Code + pricing fields — pre-fill from Step 1 suggestion
  const [code, setCode] = useState(() => generateCode(formInput.category));
  const [priceTl, setPriceTl] = useState(suggestedPrice);
  const [costTl, setCostTl] = useState(suggestedCost);
  const [stockQty, setStockQty] = useState("50");

  // When streaming finishes, sync parsed into local editable state (once)
  const syncedRef = useRef(false);
  useEffect(() => {
    if (!isStreaming && parsed.name && !syncedRef.current) {
      syncedRef.current = true;
      setLocalName(parsed.name);
      setLocalShort(parsed.short_description);
      setLocalLong(parsed.long_description);
    }
  }, [isStreaming, parsed.name, parsed.short_description, parsed.long_description]);

  // Fire generation on mount
  useEffect(() => {
    if (!startedRef.current) {
      startedRef.current = true;
      void generate(formInput);
    }
    return () => {
      reset();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Displayed values: while streaming show live parsed, after done show local edits
  const displayName = isStreaming ? (parsed.name || "") : localName;
  const displayShort = isStreaming ? (parsed.short_description || "") : localShort;
  const displayLong = isStreaming ? (parsed.long_description || "") : localLong;
  const displayKeywords = parsed.seo_keywords;

  const { mutate: saveProduct, isPending: isSaving } = useMutation({
    mutationFn: (body: ProductCreateRequest) => api.products.create(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ["products", "list"],
      });
      void queryClient.invalidateQueries({
        queryKey: ["products", "listFull"],
      });
      toast.success("Ürün eklendi");
      onSaved();
    },
    onError: (err: unknown) => {
      const apiErr = err as { status?: number };
      if (apiErr.status === 409) {
        toast.error("Bu ürün kodu zaten kullanımda. Lütfen farklı bir kod girin.");
      } else {
        toast.error("Ürün kaydedilemedi. Lütfen tekrar deneyin.");
      }
    },
  });

  function handleSave() {
    const priceCents = Math.round(parseFloat(priceTl) * 100);
    const costCents = Math.round(parseFloat(costTl) * 100);
    const qty = parseInt(stockQty, 10);

    if (!code.trim()) {
      toast.error("Ürün kodu zorunludur.");
      return;
    }
    if (!localName.trim()) {
      toast.error("Ürün adı zorunludur.");
      return;
    }
    if (isNaN(priceCents) || priceCents <= 0) {
      toast.error("Geçerli bir satış fiyatı girin.");
      return;
    }
    if (isNaN(costCents) || costCents <= 0) {
      toast.error("Geçerli bir maliyet girin.");
      return;
    }
    if (isNaN(qty) || qty < 0) {
      toast.error("Geçerli bir stok miktarı girin.");
      return;
    }

    const payload: ProductCreateRequest = {
      code: code.trim(),
      name: localName.trim(),
      category: formInput.category,
      // Faz 2: ListingGenerateRequest.attributes'i direkt ProductCreate'e geçir
      attributes: formInput.attributes,
      weight_grams: formInput.weight_grams,
      price_cents: priceCents,
      cost_cents: costCents,
      stock_quantity: qty,
      materials: formInput.materials,
      is_vegan: formInput.is_vegan,
      is_handmade: formInput.is_handmade,
      short_description: localShort.trim() || undefined,
      long_description: localLong.trim() || undefined,
      seo_keywords: displayKeywords,
      is_bestseller: false,
      is_active: true,
    };

    saveProduct(payload);
  }

  return (
    <div className="space-y-5">
      {/* Status bar */}
      <div
        className={cn(
          "flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm",
          isStreaming
            ? "border border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
            : "border border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300",
        )}
        aria-live="polite"
        aria-busy={isStreaming}
      >
        {isStreaming ? (
          <>
            <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
            <span>AI içerik üretiyor...</span>
          </>
        ) : (
          <>
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>
              {error
                ? "İçerik üretilirken hata oluştu — aşağıdaki alanları manuel düzenleyebilirsiniz."
                : "İçerik hazır, düzenleyebilirsiniz."}
            </span>
          </>
        )}
      </div>

      {/* Generated fields */}
      <AIOutputWrapper>
        <section className="space-y-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            AI Tarafından Oluşturulan İçerik
          </h3>

          <div>
            <label htmlFor="wiz2-name" className={labelCls()}>
              Ürün Adı
            </label>
            <input
              id="wiz2-name"
              type="text"
              value={displayName}
              onChange={(e) => setLocalName(e.target.value)}
              disabled={isStreaming}
              className={inputCls}
              placeholder="Ürün adı üretiliyor..."
            />
          </div>

          <div>
            <label htmlFor="wiz2-short" className={labelCls()}>
              Kısa Açıklama
            </label>
            <textarea
              id="wiz2-short"
              rows={2}
              value={displayShort}
              onChange={(e) => setLocalShort(e.target.value)}
              disabled={isStreaming}
              className={cn(inputCls, "resize-none")}
              placeholder="Kısa açıklama üretiliyor..."
            />
          </div>

          <div>
            <label htmlFor="wiz2-long" className={labelCls()}>
              Uzun Açıklama
            </label>
            <textarea
              id="wiz2-long"
              rows={6}
              value={displayLong}
              onChange={(e) => setLocalLong(e.target.value)}
              disabled={isStreaming}
              className={cn(inputCls, "resize-none")}
              placeholder="Uzun açıklama üretiliyor..."
            />
          </div>

          <div>
            <span className={labelCls()}>SEO Etiketleri</span>
            {displayKeywords.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {displayKeywords.map((kw) => (
                  <span
                    key={kw}
                    className="rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary"
                  >
                    {kw}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">
                {isStreaming ? "SEO etiketleri üretiliyor..." : "Etiket bulunamadı."}
              </p>
            )}
          </div>
        </section>
      </AIOutputWrapper>

      {/* User-entry fields */}
      <section className="space-y-4 border-t border-border pt-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Ticari Bilgiler
        </h3>

        <div>
          <label htmlFor="wiz2-code" className={labelCls()}>
            Ürün Kodu *
          </label>
          <input
            id="wiz2-code"
            type="text"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className={inputCls}
            required
          />
        </div>

        <div className="grid grid-cols-3 gap-3">
          <div>
            <label htmlFor="wiz2-price" className={labelCls()}>
              Satış Fiyatı (TL) *
            </label>
            <input
              id="wiz2-price"
              type="number"
              min={0}
              step="0.01"
              value={priceTl}
              onChange={(e) => setPriceTl(e.target.value)}
              placeholder="149.90"
              className={inputCls}
              required
            />
            {suggestedPrice && (
              <p className="mt-1 text-xs text-muted-foreground">
                Önerilen: ₺{suggestedPrice} (maliyet × {isPremium ? 3 : 2})
              </p>
            )}
          </div>
          <div>
            <label htmlFor="wiz2-cost" className={labelCls()}>
              Maliyet (TL) *
            </label>
            <input
              id="wiz2-cost"
              type="number"
              min={0}
              step="0.01"
              value={costTl}
              onChange={(e) => setCostTl(e.target.value)}
              placeholder="65.00"
              className={inputCls}
              required
            />
          </div>
          <div>
            <label htmlFor="wiz2-stock" className={labelCls()}>
              Baslangic Stogu *
            </label>
            <input
              id="wiz2-stock"
              type="number"
              min={0}
              value={stockQty}
              onChange={(e) => setStockQty(e.target.value)}
              className={inputCls}
              required
            />
          </div>
        </div>
      </section>

      {/* Footer buttons */}
      <div className="flex items-center justify-between border-t border-border pt-4">
        <button
          type="button"
          onClick={onBack}
          disabled={isSaving}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-4 py-2 text-sm font-medium",
            "hover:bg-muted transition",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            "disabled:opacity-50 disabled:cursor-not-allowed",
          )}
        >
          <ChevronLeft className="h-4 w-4" />
          Geri
        </button>

        <button
          type="button"
          onClick={handleSave}
          disabled={isStreaming || isSaving}
          className={cn(
            "inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2 text-sm font-semibold text-primary-foreground",
            "hover:bg-primary/90 active:bg-primary/80 transition",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            "disabled:opacity-50 disabled:cursor-not-allowed",
          )}
        >
          {isSaving ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Kaydediliyor...
            </>
          ) : (
            "Kaydet"
          )}
        </button>
      </div>
    </div>
  );
}

// ─── Main wizard modal ────────────────────────────────────────────────────────

export function AIListingWizard({ open, onClose }: Props) {
  const { activeProfileId } = useActiveProfile();
  const [step, setStep] = useState<Step>(1);
  const [step1State, setStep1State] = useState<Step1State>(DEFAULT_STEP1);
  const [formInput, setFormInput] = useState<ListingGenerateRequest | null>(null);
  const [suggestedPrice, setSuggestedPrice] = useState("");
  const [suggestedCost, setSuggestedCost] = useState("");
  const [isPremium, setIsPremium] = useState(false);

  // Faz 3: Fetch categories from API; fallback to hardcoded list during load.
  const { data: categoriesData } = useQuery({
    queryKey: ["categories", activeProfileId],
    queryFn: () => api.categories.list(),
    staleTime: 5 * 60_000,
  });
  const categoryNames = categoriesData?.map((c) => c.name) ?? [...FALLBACK_CATEGORIES];
  const selectedCategory = categoriesData?.find((c) => c.name === step1State.category);
  const categoryFields = selectedCategory?.schema_definition?.fields ?? [];

  // Close on Escape
  useEffect(() => {
    if (!open) return;
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  // Reset to step 1 when modal closes
  useEffect(() => {
    if (!open) {
      setStep(1);
      setStep1State(DEFAULT_STEP1);
      setFormInput(null);
      setSuggestedPrice("");
      setSuggestedCost("");
      setIsPremium(false);
    }
  }, [open]);

  const handleStep1Submit = useCallback(() => {
    const fields = selectedCategory?.schema_definition?.fields ?? [];
    const req = buildGenerateRequest(step1State, fields);
    setFormInput(req);
    setSuggestedPrice(computeSuggestedPrice(step1State));
    setSuggestedCost(step1State.unit_cost_tl);
    setIsPremium(isPremiumAudience(step1State.target_audience, step1State.tone_of_voice));
    setStep(2);
  }, [step1State, selectedCategory]);

  const handleBack = useCallback(() => {
    setStep(1);
    setFormInput(null);
  }, []);

  const handleSaved = useCallback(() => {
    onClose();
  }, [onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="wiz-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden
      />

      {/* Panel */}
      <article className="relative z-10 flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-2xl">
        {/* Modal header */}
        <header className="flex items-center justify-between border-b border-border px-6 py-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" />
            <div>
              <h2 id="wiz-title" className="text-sm font-semibold">
                AI Ürün Ekleme Sihirbazı
              </h2>
              <p className="text-xs text-muted-foreground">Adım {step}/2</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className={cn(
              "rounded-md p-1.5 text-muted-foreground",
              "hover:bg-muted hover:text-foreground transition",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
            aria-label="Kapat"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        {/* Progress strip */}
        <div className="h-1 w-full bg-muted">
          <div
            className="h-full bg-primary transition-all duration-500"
            style={{ width: step === 1 ? "50%" : "100%" }}
            aria-hidden
          />
        </div>

        {/* Scrollable body */}
        <div className="flex-1 overflow-y-auto px-6 py-5">
          {step === 1 ? (
            <Step1Form
              state={step1State}
              onChange={setStep1State}
              onSubmit={handleStep1Submit}
              categories={categoryNames}
              categoryFields={categoryFields}
            />
          ) : formInput !== null ? (
            <Step2Content
              formInput={formInput}
              suggestedPrice={suggestedPrice}
              suggestedCost={suggestedCost}
              isPremium={isPremium}
              onBack={handleBack}
              onSaved={handleSaved}
            />
          ) : null}
        </div>
      </article>
    </div>
  );
}
