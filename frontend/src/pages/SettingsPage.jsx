import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'

// Setari generice minimal — pattern complet: templates/_reference / pagini din portal
export default function SettingsPage() {
  return (
    <div className="p-6 space-y-4">
      <h1 className="text-2xl font-semibold">Setări {{ORG_NAME}}</h1>
      <Card><CardHeader><CardTitle className="text-base">General</CardTitle></CardHeader>
        <CardContent className="flex items-center gap-3">
          <Button size="sm" variant="outline">Salvează (placeholder)</Button>
          <span className="text-xs text-muted-foreground">conectează cu api settings ({{DATA_ENDPOINT}})</span>
        </CardContent></Card>
    </div>
  )
}
