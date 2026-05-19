"use client";

import { useRef, useState, DragEvent, ChangeEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { UploadCloud } from "lucide-react";
import { cn } from "@/lib/utils";
import { api, uploadCsv } from "@/lib/api/client";
import type { ImportResult } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { ImportResultCard } from "./import-result-card";

export function CsvDropzone() {
  // Ensure re-renders when profile switches (query key stays static since
  // sources are not profile-scoped, but we read activeProfileId for the upload).
  useActiveProfile();

  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [selectedSource, setSelectedSource] = useState<string>("");
  const inputRef = useRef<HTMLInputElement>(null);

  const { data: sources = [] } = useQuery({
    queryKey: ["import-sources"],
    queryFn: () => api.dataImport.sources(),
    staleTime: Infinity,
  });

  async function handleFile(file: File) {
    if (!file.name.endsWith(".csv") && !file.name.endsWith(".txt")) {
      toast.error("Yalnızca .csv veya .txt uzantılı dosyalar desteklenmektedir.");
      return;
    }

    setIsUploading(true);
    setResult(null);

    try {
      const importResult = await uploadCsv(file, selectedSource || undefined);
      setResult(importResult);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Bilinmeyen bir hata oluştu.";
      toast.error(`İçe aktarma başarısız: ${message}`);
    } finally {
      setIsUploading(false);
      // Reset the file input so the same file can be re-uploaded
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  function onDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(true);
  }

  function onDragLeave(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(false);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) void handleFile(file);
  }

  function onInputChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) void handleFile(file);
  }

  function openPicker() {
    inputRef.current?.click();
  }

  return (
    <div className="space-y-4">
      {/* Source selector */}
      <div className="flex flex-col gap-1">
        <label
          htmlFor="import-source"
          className="text-sm font-medium text-foreground"
        >
          Kaynak Platform
        </label>
        <select
          id="import-source"
          value={selectedSource}
          onChange={(e) => setSelectedSource(e.target.value)}
          disabled={isUploading}
          className={cn(
            "w-full rounded-md border border-input bg-background px-3 py-2 text-sm",
            "focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-1",
            "disabled:cursor-not-allowed disabled:opacity-50",
          )}
        >
          <option value="">Otomatik Algıla</option>
          {sources.map((s) => (
            <option key={s.source} value={s.source}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      {/* Drop zone */}
      <div
        role="button"
        tabIndex={0}
        aria-label="CSV dosyası yüklemek için tıklayın veya sürükleyin"
        onClick={openPicker}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openPicker();
          }
        }}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        className={cn(
          "relative flex min-h-[180px] cursor-pointer flex-col items-center justify-center",
          "rounded-xl border-2 border-dashed transition-colors duration-150",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
          isDragging
            ? "border-primary bg-primary/5"
            : "border-muted-foreground/30 hover:border-primary/50 hover:bg-muted/40",
          isUploading && "pointer-events-none opacity-70",
        )}
      >
        {isUploading ? (
          /* Loading state — inline spinner */
          <span
            role="status"
            aria-label="Yükleniyor"
            className="flex flex-col items-center gap-3"
          >
            <svg
              className="h-8 w-8 animate-spin text-primary"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
              aria-hidden
            >
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
              />
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
              />
            </svg>
            <span className="text-sm text-muted-foreground">İçe aktarılıyor...</span>
          </span>
        ) : isDragging ? (
          /* Dragging state */
          <span className="flex flex-col items-center gap-2 text-primary">
            <UploadCloud className="h-10 w-10" aria-hidden />
            <span className="text-sm font-medium">Dosyayı buraya bırakın</span>
          </span>
        ) : (
          /* Idle state */
          <span className="flex flex-col items-center gap-2 text-center">
            <UploadCloud
              className="h-10 w-10 text-muted-foreground/60"
              aria-hidden
            />
            <span className="text-sm font-medium text-foreground">
              CSV dosyanızı buraya sürükleyin veya tıklayın
            </span>
            <span className="text-xs text-muted-foreground">
              Trendyol · Hepsiburada
            </span>
          </span>
        )}
      </div>

      {/* Hidden file input */}
      <input
        ref={inputRef}
        type="file"
        accept=".csv,.txt"
        className="sr-only"
        aria-hidden
        tabIndex={-1}
        onChange={onInputChange}
      />

      {/* Result card */}
      {result !== null && <ImportResultCard result={result} />}
    </div>
  );
}
