import { Link } from 'react-router-dom'
export default function PageNotFound() {
  return (
    <div style={{ minHeight: '60vh', display: 'grid', placeItems: 'center' }}>
      <div style={{ textAlign: 'center' }}>
        <p style={{ fontSize: 26, fontWeight: 600, marginBottom: 8 }}>Pagina nu a fost găsită</p>
        <Link to="/" style={{ color: '#0E7490', textDecoration: 'underline' }}>Înapoi acasă</Link>
      </div>
    </div>
  )
}
