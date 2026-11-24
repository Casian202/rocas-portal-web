import React from 'react'
import PortalLayout from '@/components/rocas/PortalLayout'

/* SolidCraft — Proiectare. Pagina găzduiește motorul SolidCraft (aplicație web externă)
   într-un iframe full-height; portalul trimite JWT-ul prin postMessage (same-origin 
   localStorage compat). Nu are state care poate cauză React #31. */
export default function SolidCraftProiectare() {
  const iframeRef = React.useRef(null)
  return (
    <PortalLayout active="/rocas/solidcraft">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">SolidCraft — Proiectare</h1>
          <p className="mt-1 text-sm text-slate-500">
            Modelarea parametrică rulează în motorul SolidCraft; portalul leagă proiectul,
            scanarea sursă și scripturile.
          </p>
        </div>
      </div>
      <div className="relative overflow-hidden rounded-lg border mt-4"
        style={{ height: 'calc(100vh - 210px)', minHeight: 500 }}>
        <iframe
          key="sc"
          src={`/eng-swc/index.html?token=${localStorage.getItem("rocas_token") || ""}&project=${""}`}
          title="SolidCraft Engine"
          className="absolute inset-0 h-full w-full"
          ref={iframeRef}
        />
      </div>
    </PortalLayout>
  )
}
