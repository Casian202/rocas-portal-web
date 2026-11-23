import { useSiteSettings } from '@/lib/SiteSettingsContext'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'

// Dashboard generic minimal — înlocuiește cu template-urile din templates/ (landing/dashboard/editor-with-canvas)
export default function Dashboard() {
    const rows = [] // {{LIST_ITEMS}} — conectează la api.users.list() / api.notifications.list() etc.
  return (
    <div className="p-6 space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">Bine ai venit la {{ORG_NAME}}</h1>
        <p className="text-sm text-muted-foreground">Scaffold funcțional generat din A.R.I.S. Generator Web.</p>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        {['Module A','Module B','Setări'].map((t)=>{
          return (
            <Card key={t}><CardHeader><CardTitle className="text-base">{t}</CardTitle></CardHeader>
              <CardContent><Button variant="outline" size="sm" onClick={()=>window.location.reload()}>Deschide (placeholder)</Button></CardContent></Card>
          )
        })}
      </div>
      <p className="text-xs text-muted-foreground">Liste: {rows.length} — conectează-le la endpoint-urile proprii ({{DATA_ENDPOINT}}).</p>
    </div>
  )
}
