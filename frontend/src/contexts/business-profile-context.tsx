"use client";

import { createContext, useCallback, useContext, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { setActiveProfileId, getActiveProfileId } from "@/lib/api/client";

interface BusinessProfileContextValue {
  activeProfileId: number;
  switchProfile: (id: number) => void;
}

const BusinessProfileContext = createContext<BusinessProfileContextValue>({
  activeProfileId: 1,
  switchProfile: () => {},
});

export function BusinessProfileProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [activeProfileId, setActiveProfileIdState] = useState<number>(getActiveProfileId);

  const switchProfile = useCallback(
    (id: number) => {
      setActiveProfileId(id);
      setActiveProfileIdState(id);
      // Invalidate everything so all pages re-fetch with the new profile
      void queryClient.invalidateQueries();
    },
    [queryClient],
  );

  return (
    <BusinessProfileContext.Provider value={{ activeProfileId, switchProfile }}>
      {children}
    </BusinessProfileContext.Provider>
  );
}

export function useActiveProfile(): BusinessProfileContextValue {
  return useContext(BusinessProfileContext);
}
