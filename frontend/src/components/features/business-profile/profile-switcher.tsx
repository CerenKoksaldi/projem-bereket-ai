"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { Building2, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export function ProfileSwitcher() {
  const { activeProfileId, switchProfile } = useActiveProfile();

  const { data: profiles = [] } = useQuery({
    queryKey: ["business-profiles"],
    queryFn: () => api.businessProfile.list(),
    staleTime: 5 * 60_000,
  });

  if (profiles.length <= 1) return null; // don't render if only one profile

  return (
    <div className="relative">
      <select
        value={activeProfileId}
        onChange={(e) => switchProfile(Number(e.target.value))}
        className={cn(
          "appearance-none flex items-center gap-2 rounded-md border border-border bg-card",
          "pl-8 pr-6 py-1.5 text-xs font-medium cursor-pointer",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          "hover:bg-muted transition",
        )}
        aria-label="Aktif işletme profili seç"
      >
        {profiles.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name} ({p.sector})
          </option>
        ))}
      </select>
      <Building2 className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
      <ChevronDown className="pointer-events-none absolute right-1.5 top-1/2 -translate-y-1/2 h-3 w-3 text-muted-foreground" />
    </div>
  );
}
