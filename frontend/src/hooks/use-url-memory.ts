"use client";

import { useEffect, useRef } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

/**
 * Bir sayfanın URL search params'ını sessionStorage'a hatırlar.
 * - Mount'ta: URL boşsa ve kayıt varsa, URL'i restore eder
 * - URL her değiştiğinde: yeni search string'i kaydeder
 *
 * Tab içinde yaşar, tab kapatınca silinir.
 */
export function useUrlMemory(storageKey: string): void {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const hasRestored = useRef(false);

  // Mount: kullanıcı params'sız geldiyse, son state'i restore et
  useEffect(() => {
    if (hasRestored.current) return;
    hasRestored.current = true;
    if (searchParams.toString()) return; // explicit param var, dokunma
    try {
      const saved = sessionStorage.getItem(storageKey);
      if (saved) {
        router.replace(`${pathname}?${saved}`, { scroll: false });
      }
    } catch {
      // sessionStorage erişilemez — sessizce yoksay
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // URL her değişimde sessionStorage'a yaz
  useEffect(() => {
    const qs = searchParams.toString();
    try {
      if (qs) {
        sessionStorage.setItem(storageKey, qs);
      } else {
        sessionStorage.removeItem(storageKey);
      }
    } catch {
      // quota / private mode
    }
  }, [searchParams, storageKey]);
}
