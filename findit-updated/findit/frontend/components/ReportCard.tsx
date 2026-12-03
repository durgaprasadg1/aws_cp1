import Link from "next/link";
import { Badge, Card } from "./ui";

export default function ReportCard({ r, children }: { r: any; children?: React.ReactNode }) {
  return (
    <Card>
      {r.imageUrl && /* eslint-disable-next-line @next/next/no-img-element */ <img src={r.imageUrl} alt={r.itemName} className="mb-3 h-40 w-full rounded-lg object-cover" />}
      <div className="mb-2 flex flex-wrap gap-2"><Badge tone={r.type === "LOST" ? "lav" : "olive"}>{r.type}</Badge><Badge>{r.category}</Badge><Badge tone={r.status === "ACTIVE" ? "olive" : "ink"}>{r.status}</Badge></div>
      <Link href={`/items/${r.reportId}`} className="text-xl font-bold underline">{r.itemName}</Link>
      <p className="mt-1 line-clamp-3">{r.description}</p>
      <p className="mt-1 text-sm">📍 {r.location} · {r.lostFoundDate}</p>
      {children}
    </Card>
  );
}
