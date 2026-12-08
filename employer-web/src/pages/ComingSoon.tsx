import { Card } from '@/components/ui/card'

export default function ComingSoon({ title, milestone }: { title: string; milestone: string }) {
  return (
    <div>
      <h1 className="mb-4 text-2xl font-bold">{title}</h1>
      <Card><p className="text-muted">This page is not built yet. It arrives in milestone {milestone}.</p></Card>
    </div>
  )
}
