import { OngoruClient } from "./_components/ongoru-client";

export const dynamic = "force-dynamic";

export default function OngoruPage() {
  return (
    <div className="space-y-6">
      <OngoruClient />
    </div>
  );
}
