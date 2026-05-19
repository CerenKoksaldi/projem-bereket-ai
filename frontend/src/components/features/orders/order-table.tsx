"use client";

import { Fragment, useState } from "react";
import { ChevronDown, ChevronRight, ShieldAlert, TruckIcon, FileText, Minus, Plus } from "lucide-react";
import { toast } from "sonner";
import type { OrderRead } from "@/lib/api/client";
import { api } from "@/lib/api/client";
import { cn, formatTRY } from "@/lib/utils";
import { OrderRiskModal } from "./order-risk-modal";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const STATUS_COLORS: Record<string, string> = {
  "hazırlanıyor": "bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-200",
  "kargoda": "bg-purple-100 text-purple-900 dark:bg-purple-950 dark:text-purple-200",
  "teslim edildi": "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  "iptal": "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  "iade": "bg-orange-100 text-orange-900 dark:bg-orange-950 dark:text-orange-200",
};

function StatusBadge({ status }: { status: string }) {
  const color = STATUS_COLORS[status.toLowerCase()] ?? "bg-muted text-muted-foreground";
  const label = status
    .split(" ")
    .map((w) => w.charAt(0).toLocaleUpperCase("tr-TR") + w.slice(1))
    .join(" ");
  return (
    <span className={cn("inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium", color)}>
      {label}
    </span>
  );
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("tr-TR", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

interface Props {
  orders: OrderRead[];
  isLoading: boolean;
  pageOffset?: number;
}

export function OrderTable({ orders, isLoading, pageOffset = 0 }: Props) {
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [riskOrder, setRiskOrder] = useState<OrderRead | null>(null);
  const [stockLoading, setStockLoading] = useState<Set<number>>(new Set());

  function toggle(id: number) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function handleStockAdjust(order: OrderRead, direction: "deduct" | "restore") {
    const itemIds = order.items.map((it) => it.product_id);
    setStockLoading((prev) => {
      const next = new Set(prev);
      itemIds.forEach((id) => next.add(id));
      return next;
    });
    try {
      await Promise.all(
        order.items.map((it) =>
          api.products.adjustStock(
            it.product_id,
            direction === "deduct" ? -it.quantity : it.quantity,
          ),
        ),
      );
      toast.success(
        direction === "deduct"
          ? "Stoklar güncellendi — ürünler stoktan düşüldü."
          : "Stoklar güncellendi — ürünler stoğa eklendi.",
      );
    } catch {
      toast.error("Stok güncellenirken hata oluştu.");
    } finally {
      setStockLoading((prev) => {
        const next = new Set(prev);
        itemIds.forEach((id) => next.delete(id));
        return next;
      });
    }
  }

  if (isLoading) {
    return (
      <div className="rounded-xl border border-border bg-card p-6">
        <div className="space-y-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-10 animate-pulse rounded-md bg-muted/60" />
          ))}
        </div>
      </div>
    );
  }

  if (orders.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-card p-12 text-center text-sm text-muted-foreground">
        Bu filtreyle sipariş bulunamadı.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-card">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-border bg-muted/30 text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="w-8 px-3 py-3"></th>
              <th className="w-8 px-3 py-3 text-right">#</th>
              <th className="px-3 py-3 text-left">Sipariş</th>
              <th className="px-3 py-3 text-left">Tarih</th>
              <th className="px-3 py-3 text-left">Müşteri</th>
              <th className="px-3 py-3 text-left">Durum</th>
              <th className="px-3 py-3 text-right">Tutar</th>
              <th className="px-3 py-3 text-left">Şehir</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((order, index) => {
              const isOpen = expanded.has(order.id);
              return (
                <Fragment key={order.id}>
                  <tr className="border-b border-border last:border-0 hover:bg-muted/30">
                    <td className="px-3 py-3 align-middle">
                      <button
                        type="button"
                        onClick={() => toggle(order.id)}
                        aria-expanded={isOpen}
                        aria-label={isOpen ? "Detayı gizle" : "Detayı göster"}
                        className="rounded p-1 hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {isOpen ? (
                          <ChevronDown className="h-4 w-4" />
                        ) : (
                          <ChevronRight className="h-4 w-4" />
                        )}
                      </button>
                    </td>
                    <td className="px-3 py-3 text-right text-xs tabular-nums text-muted-foreground">{pageOffset + index + 1}</td>
                    <td className="px-3 py-3 font-mono text-xs">{order.external_id}</td>
                    <td className="px-3 py-3">{formatDate(order.order_date)}</td>
                    <td className="px-3 py-3">
                      <span className="text-sm">{order.customer_email}</span>
                    </td>
                    <td className="px-3 py-3">
                      <StatusBadge status={order.status} />
                    </td>
                    <td className="px-3 py-3 text-right font-medium">
                      {formatTRY(order.total_cents)}
                    </td>
                    <td className="px-3 py-3 text-muted-foreground">
                      {order.shipping_city ?? "—"}
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="bg-muted/20 border-b border-border">
                      <td colSpan={8} className="px-6 py-4">
                        <div className="space-y-2">
                          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                            Sipariş Kalemleri
                          </p>
                          <ul className="divide-y divide-border rounded-lg border border-border bg-card">
                            {order.items.map((it) => (
                              <li
                                key={it.id}
                                className="flex items-center justify-between gap-4 px-4 py-2 text-sm"
                              >
                                <div className="flex flex-col">
                                  <span className="font-medium">
                                    {it.product_name_snapshot}
                                  </span>
                                  <span className="text-xs text-muted-foreground">
                                    {it.product_code ?? "—"} · {it.quantity} adet ·{" "}
                                    {formatTRY(it.unit_price_cents)} / adet
                                  </span>
                                </div>
                                <span className="font-semibold">
                                  {formatTRY(it.subtotal_cents)}
                                </span>
                              </li>
                            ))}
                          </ul>
                          {order.cargo_company && (
                            <p className="text-xs text-muted-foreground">
                              Kargo: {order.cargo_company}
                              {order.tracking_number ? ` · ${order.tracking_number}` : ""}
                            </p>
                          )}

                          {/* Action buttons */}
                          <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
                            {/* Risk Analysis */}
                            <button
                              type="button"
                              onClick={() => setRiskOrder(order)}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded-md border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800",
                                "hover:bg-amber-100 transition dark:border-amber-700 dark:bg-amber-950 dark:text-amber-200 dark:hover:bg-amber-900",
                              )}
                            >
                              <ShieldAlert className="h-3.5 w-3.5" />
                              Risk Analizi
                            </button>

                            {/* Stok Düş */}
                            <button
                              type="button"
                              onClick={() => void handleStockAdjust(order, "deduct")}
                              disabled={order.items.some((it) => stockLoading.has(it.product_id))}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                                "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
                              )}
                            >
                              <Minus className="h-3.5 w-3.5" />
                              Stoktan Düş
                            </button>

                            {/* Stoğa İade */}
                            <button
                              type="button"
                              onClick={() => void handleStockAdjust(order, "restore")}
                              disabled={order.items.some((it) => stockLoading.has(it.product_id))}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                                "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
                              )}
                            >
                              <Plus className="h-3.5 w-3.5" />
                              Stoğa İade Et
                            </button>

                            {/* PDF Invoice */}
                            <a
                              href={`${API_BASE_URL}/api/v1/orders/${order.id}/invoice`}
                              download={`fatura_${order.external_id}.pdf`}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                                "hover:bg-muted transition",
                              )}
                            >
                              <FileText className="h-3.5 w-3.5" />
                              Fatura İndir
                            </a>

                            {/* PDF Cargo Label */}
                            <a
                              href={`${API_BASE_URL}/api/v1/orders/${order.id}/cargo-label`}
                              download={`kargo_${order.external_id}.pdf`}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                                "hover:bg-muted transition",
                              )}
                            >
                              <TruckIcon className="h-3.5 w-3.5" />
                              Kargo Etiketi
                            </a>
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {riskOrder && (
        <OrderRiskModal
          order={riskOrder}
          open={riskOrder !== null}
          onClose={() => setRiskOrder(null)}
        />
      )}
    </div>
  );
}
