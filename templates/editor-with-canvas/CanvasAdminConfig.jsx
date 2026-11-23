import React, { useState, useMemo, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { cn } from '@/lib/utils';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import { useConfirm } from '@/components/ui/ConfirmHost';
import {
  Users, Search, Save, Loader2, Check, Palette, Shield, Info,
  LayoutTemplate, Plus, Trash2, Pencil,
} from 'lucide-react';

// ------------------------------------------------------------------ UserAccessList
// Identic cu cel din AqaPdfAdminConfig — aceleasi reguli de acces
function UserAccessList({ allowedUsers, allUsers, onToggleUser, onSetAll, searchQuery, setSearchQuery }) {
  const allAllowed = allowedUsers === 'all';

  const filteredUsers = React.useMemo(() => {
    if (!allUsers) return [];
    const q = (searchQuery || '').toLowerCase().trim();
    if (!q) return allUsers;
    return allUsers.filter(u =>
      (u.full_name || '').toLowerCase().includes(q) ||
      (u.email || '').toLowerCase().includes(q) ||
      (u.department || '').toLowerCase().includes(q)
    );
  }, [allUsers, searchQuery]);

  const enabledCount = allAllowed
    ? (allUsers?.length || 0)
    : (Array.isArray(allowedUsers) ? allowedUsers.length : 0);

  return (
    <Card className="border">
      <CardHeader className="pb-3 px-4 pt-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-violet-600" />
            <CardTitle className="text-base">Acces utilizatori</CardTitle>
            <Badge variant="secondary">{enabledCount} / {allUsers?.length || 0}</Badge>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-gray-500">Toți utilizatorii</span>
            <Switch
              checked={allAllowed}
              onCheckedChange={onSetAll}
            />
          </div>
        </div>
        {!allAllowed && (
          <div className="relative mt-3">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <Input
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              placeholder="Caută utilizator..."
              className="pl-9 h-9 text-sm"
            />
          </div>
        )}
      </CardHeader>

      {!allAllowed && (
        <CardContent className="p-0 border-t">
          <div className="max-h-[360px] overflow-y-auto overscroll-contain">
            {filteredUsers.length === 0 && (
              <div className="text-center py-8 text-gray-400 text-sm">
                {searchQuery ? 'Niciun utilizator găsit' : 'Nu există utilizatori'}
              </div>
            )}
            {filteredUsers.map(u => {
              const isSelected = Array.isArray(allowedUsers) && allowedUsers.includes(u.email);
              return (
                <button
                  key={u.id}
                  type="button"
                  onClick={() => onToggleUser(u.email, !isSelected)}
                  className={cn(
                    'w-full flex items-center gap-3 px-4 py-3 text-left transition-colors border-b last:border-b-0 min-h-[56px]',
                    isSelected ? 'bg-violet-50 hover:bg-violet-100' : 'hover:bg-gray-50'
                  )}
                >
                  <div className={cn(
                    'w-8 h-8 rounded-full flex-shrink-0 flex items-center justify-center text-white text-xs font-semibold',
                    isSelected ? 'bg-violet-500' : 'bg-gray-300'
                  )}>
                    {isSelected
                      ? <Check className="w-4 h-4" />
                      : (u.full_name?.[0] || u.email?.[0] || '?').toUpperCase()}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-gray-800 truncate">{u.full_name || u.email}</p>
                    <p className="text-xs text-gray-500 truncate">{u.email}</p>
                    {u.department && <p className="text-xs text-gray-400 truncate">{u.department}</p>}
                  </div>
                  <Badge
                    variant={isSelected ? 'default' : 'outline'}
                    className={cn('flex-shrink-0 text-xs', isSelected ? 'bg-violet-500' : '')}
                  >
                    {u.role || 'user'}
                  </Badge>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2 p-3 border-t bg-gray-50 flex-wrap">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => allUsers?.forEach(u => onToggleUser(u.email, true))}
              className="text-xs h-8"
            >
              Selectează toți
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => allUsers?.forEach(u => onToggleUser(u.email, false))}
              className="text-xs h-8"
            >
              Deselectează toți
            </Button>
            <span className="text-xs text-gray-500 ml-auto">
              {Array.isArray(allowedUsers) ? allowedUsers.length : 0} selectați
            </span>
          </div>
        </CardContent>
      )}
    </Card>
  );
}

// ------------------------------------------------------------------ CanvasAdminConfig
export default function CanvasAdminConfig() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState('access'); // 'access' | 'templates'

  const [allowedUsers, setAllowedUsers] = useState('all');
  const [enabled, setEnabled] = useState(true);
  const [userSearch, setUserSearch] = useState('');
  const [initialized, setInitialized] = useState(false);

  // Fetch current config
  const { data: savedConfig, isLoading: configLoading } = useQuery({
    queryKey: ['canvas-admin-config'],
    queryFn: async () => {
      const token = localStorage.getItem('admin_token');
      const r = await axios.get('/api/canvas/config', {
        headers: { Authorization: `Bearer ${token}` },
      });
      return r.data;
    },
    staleTime: 5 * 60 * 1000,
  });

  // Sync state when config loads
  React.useEffect(() => {
    if (savedConfig && !initialized) {
      setAllowedUsers(savedConfig.allowed_users ?? 'all');
      setEnabled(savedConfig.enabled !== false);
      setInitialized(true);
    }
  }, [savedConfig, initialized]);

  // Fetch all users
  const { data: allUsers } = useQuery({
    queryKey: ['all-users-canvas'],
    queryFn: async () => {
      const token = localStorage.getItem('admin_token');
      const r = await axios.get('/api/users', {
        headers: { Authorization: `Bearer ${token}` },
      });
      return r.data;
    },
    staleTime: 5 * 60 * 1000,
  });

  // Save mutation
  const saveMutation = useMutation({
    mutationFn: async () => {
      const token = localStorage.getItem('admin_token');
      const r = await axios.put('/api/admin/canvas/config',
        { allowed_users: allowedUsers, enabled },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      return r.data;
    },
    onSuccess: () => {
      toast.success('Configurație salvată!');
      queryClient.invalidateQueries({ queryKey: ['canvas-admin-config'] });
      queryClient.invalidateQueries({ queryKey: ['canvas-config'] });
    },
    onError: () => toast.error('Eroare la salvarea configurației'),
  });

  const handleToggleUser = (email, val) => {
    setAllowedUsers(prev => {
      const list = prev === 'all' ? (allUsers?.map(u => u.email) || []) : [...(Array.isArray(prev) ? prev : [])];
      if (val) return [...new Set([...list, email])];
      return list.filter(e => e !== email);
    });
  };

  const handleSetAll = (val) => {
    setAllowedUsers(val ? 'all' : []);
  };

  if (configLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="w-6 h-6 animate-spin text-violet-500" />
      </div>
    );
  }

  const accessCount = allowedUsers === 'all'
    ? (allUsers?.length || 0)
    : (Array.isArray(allowedUsers) ? allowedUsers.length : 0);

  return (
    <div className="space-y-6">
      {/* Header card */}
      <Card className="border-violet-200 bg-gradient-to-r from-violet-50 to-indigo-50">
        <CardContent className="pt-5 pb-4">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-gradient-to-br from-violet-500 to-indigo-600 rounded-xl shadow">
                <Palette className="w-5 h-5 text-white" />
              </div>
              <div>
                <h3 className="font-semibold text-slate-900">Design Studio — Canvas</h3>
                <p className="text-sm text-slate-500">Editor grafic Canva-like pentru utilizatori</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Badge
                variant="outline"
                className={cn(
                  'text-xs gap-1.5',
                  enabled
                    ? 'border-green-300 text-green-700 bg-green-50'
                    : 'border-red-300 text-red-700 bg-red-50'
                )}
              >
                <Shield className="w-3 h-3" />
                {accessCount} utilizatori cu acces
              </Badge>
            </div>
          </div>

          {/* Enabled toggle */}
          <div className="mt-4 flex items-center justify-between p-3 bg-white rounded-lg border border-violet-100">
            <div className="flex items-center gap-2">
              <Info className="w-4 h-4 text-slate-400" />
              <span className="text-sm font-medium text-slate-700">Design Studio activat</span>
              <span className="text-xs text-slate-400">(dacă e dezactivat, nimeni nu vede modulul)</span>
            </div>
            <Switch checked={enabled} onCheckedChange={setEnabled} />
          </div>
        </CardContent>
      </Card>

      {/* Tabs */}
      <div className="flex gap-1 border-b pb-0">
        {[
          { id: 'access', label: 'Acces utilizatori', icon: Users },
          { id: 'templates', label: 'Templates custom', icon: LayoutTemplate },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={cn(
              'flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 -mb-px transition-colors',
              tab === id
                ? 'border-violet-600 text-violet-700'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            )}
          >
            <Icon className="w-4 h-4" />
            {label}
          </button>
        ))}
      </div>

      {tab === 'access' && enabled && (
        <>
          <UserAccessList
            allowedUsers={allowedUsers}
            allUsers={allUsers}
            onToggleUser={handleToggleUser}
            onSetAll={handleSetAll}
            searchQuery={userSearch}
            setSearchQuery={setUserSearch}
          />
          <div className="flex justify-end">
            <Button
              onClick={() => saveMutation.mutate()}
              disabled={saveMutation.isPending}
              className="bg-violet-600 hover:bg-violet-700 text-white gap-2"
            >
              {saveMutation.isPending
                ? <Loader2 className="w-4 h-4 animate-spin" />
                : <Save className="w-4 h-4" />}
              Salvează configurația
            </Button>
          </div>
        </>
      )}

      {tab === 'templates' && (
        <TemplatesTab />
      )}
    </div>
  );
}

// ---- MiniCanvasPreview — renders canvas_json filling its container
// fill=false: container sized by aspect-ratio + maxH (used outside card grid)
// fill=true:  container sized by parent, canvas scales to FILL HEIGHT and is centered
//             horizontally (wide templates clip slightly at sides — OK for previews)
function MiniCanvasPreview({ tpl, maxH = 200, fill = false }) {
  const outerRef = useRef(null);
  const innerRef = useRef(null);
  const fcRef = useRef(null);
  const [ready, setReady] = useState(false);
  const isBlank = !!tpl?.id?.includes('blank');

  useEffect(() => {
    if (!tpl?.canvas_json || isBlank || !outerRef.current || !innerRef.current) return;
    let alive = true;
    let rendered = false;

    const doRender = (cw, ch) => {
      if (!alive || rendered || !innerRef.current) return;
      rendered = true;
      setReady(false);
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
      innerRef.current.innerHTML = '';

      let scale;
      if (fill) {
        scale = Math.max(cw / tpl.width, ch / tpl.height);
      } else {
        scale = cw / tpl.width;
      }
      if (scale <= 0) return;
      const dpr = window.devicePixelRatio || 1;
      const w = Math.round(tpl.width * scale);
      const h = Math.round(tpl.height * scale);
      const el = document.createElement('canvas');
      el.width = Math.round(w * dpr); el.height = Math.round(h * dpr);
      el.style.width = w + 'px'; el.style.height = h + 'px';
      innerRef.current.appendChild(el);

      (async () => {
        try {
          const mod = await import('fabric');
          if (!alive) return;
          const fabric = mod.fabric || mod.default || mod;
          const fc = new fabric.StaticCanvas(el, { width: Math.round(w * dpr), height: Math.round(h * dpr) });
          fcRef.current = fc;
          fc.setZoom(scale * dpr);
          const raw = typeof tpl.canvas_json === 'string' ? JSON.parse(tpl.canvas_json) : tpl.canvas_json;
          let pageJson = raw;
          if (raw?.pages?.length > 0) {
            const fp = raw.pages[0];
            pageJson = fp.json ? (typeof fp.json === 'string' ? JSON.parse(fp.json) : fp.json) : raw;
          }
          await new Promise(res => {
            if (!alive) { res(); return; }
            fc.loadFromJSON(pageJson, () => { if (alive) fc.renderAll(); res(); });
          });
          if (alive) setReady(true);
        } catch {}
      })();
    };

    const ro = new ResizeObserver(entries => {
      if (rendered) return;
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        if (width > 10 && height > 10) { doRender(width, height); break; }
      }
    });
    ro.observe(outerRef.current);
    const cw = outerRef.current.clientWidth;
    const ch = outerRef.current.clientHeight || Math.round(cw * tpl.height / tpl.width);
    if (cw > 10) doRender(cw, ch);
    // rAF retry: catches layout that settles one frame after mount
    const rafId = requestAnimationFrame(() => {
      if (!rendered && outerRef.current) {
        const cw2 = outerRef.current.clientWidth;
        const ch2 = outerRef.current.clientHeight || Math.round(cw2 * tpl.height / tpl.width);
        if (cw2 > 10) doRender(cw2, ch2);
      }
    });

    return () => {
      alive = false;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
    };
   
  }, [tpl, fill]);

  const ar = tpl?.width && tpl?.height ? `${tpl.width} / ${tpl.height}` : '16 / 9';

  // fill=true: parent controls both dimensions, canvas fills height, centered horizontally
  if (fill) {
    return (
      <div ref={outerRef} className="w-full h-full relative overflow-hidden bg-slate-100">
        <div
          ref={innerRef}
          className="absolute"
          style={{ lineHeight: 0, top: '50%', left: '50%', transform: 'translate(-50%, -50%)' }}
        />
        {!ready && !isBlank && (
          <div className="absolute inset-0 flex items-center justify-center">
            <Loader2 className="w-5 h-5 animate-spin text-slate-300" />
          </div>
        )}
      </div>
    );
  }

  // fill=false: aspect-ratio drives height, clipped at maxH
  return (
    <div className="w-full overflow-hidden bg-slate-100" style={{ maxHeight: maxH }}>
      <div ref={outerRef} className="relative w-full" style={{ aspectRatio: ar }}>
        <div ref={innerRef} className="absolute inset-0 flex items-start justify-center" style={{ lineHeight: 0 }} />
        {!ready && !isBlank && (
          <div className="absolute inset-0 flex items-center justify-center">
            <Loader2 className="w-4 h-4 animate-spin text-slate-300" />
          </div>
        )}
      </div>
    </div>
  );
}

// ---- BuiltinTemplateCard — full-bleed preview for ALL aspect ratios
// Portrait (ar < 0.75) spans 2 grid rows; landscape/square spans 1.
// Canvas scales to fill card height, centered horizontally.
function BuiltinTemplateCard({ tpl, onCloneAndEdit, isCloning }) {
  const CATEGORY_COLORS = {
    'Prezentare': 'bg-violet-100 text-violet-700',
    'Social Media': 'bg-pink-100 text-pink-700',
    'Document': 'bg-blue-100 text-blue-700',
    'Banner': 'bg-cyan-100 text-cyan-700',
    'Business': 'bg-amber-100 text-amber-700',
    'Flyer': 'bg-rose-100 text-rose-700',
  };
  const catColor = CATEGORY_COLORS[tpl.category] || 'bg-slate-100 text-slate-700';
  const ar = tpl.width / tpl.height;
  const isPortrait = ar < 0.75;
  const isLandscape = ar > 1.3;

  return (
    <div
      className="relative border border-slate-200 rounded-xl overflow-hidden bg-slate-900 hover:border-violet-300 hover:shadow-md transition-all"
      style={{ gridRow: isPortrait ? 'span 2' : 'span 1', gridColumn: isLandscape ? 'span 2' : 'span 1' }}
    >
      {/* Full-bleed canvas */}
      <div className="absolute inset-0">
        <MiniCanvasPreview tpl={tpl} fill />
      </div>
      {/* Bottom gradient overlay */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/85 via-black/50 to-transparent pt-10 pb-3 px-3 flex flex-col gap-1.5">
        <p className="text-white text-sm font-bold truncate leading-tight">{tpl.title}</p>
        <p className="text-white/60 text-[11px]">{tpl.width}×{tpl.height}px</p>
        <button
          onClick={onCloneAndEdit}
          disabled={isCloning}
          className="mt-1 flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium bg-white/20 hover:bg-white/30 text-white rounded-lg transition-colors backdrop-blur-sm disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isCloning ? <Loader2 className="w-3 h-3 animate-spin" /> : <Pencil className="w-3 h-3" />}
          {isCloning ? 'Se creează copia...' : 'Editează (creează copie)'}
        </button>
      </div>
      {/* Top badges */}
      <Badge className={cn('absolute top-2 left-2 text-[10px] px-1.5 py-0.5 font-medium', catColor)}>
        {tpl.category || 'General'}
      </Badge>
      <span className="absolute top-2 right-2 bg-black/40 text-white text-[10px] px-1.5 py-0.5 rounded-full">
        built-in
      </span>
    </div>
  );
}

// ------------------------------------------------------------------ TemplatesTab
const CATEGORIES = ['Prezentare', 'Document', 'Social Media', 'Banner', 'Business', 'Flyer'];
const PRESETS = [
  { label: 'Prezentare 16:9', w: 1280, h: 720 },
  { label: 'A4 Portrait', w: 794, h: 1123 },
  { label: 'A4 Landscape', w: 1123, h: 794 },
  { label: 'Social Media 1:1', w: 1080, h: 1080 },
  { label: 'Story 9:16', w: 1080, h: 1920 },
  { label: 'Banner web', w: 1200, h: 400 },
  { label: 'Card vizită', w: 900, h: 500 },
  { label: 'Custom', w: null, h: null },
];

function TemplatesTab() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [createOpen, setCreateOpen] = useState(false);
  const [editMeta, setEditMeta] = useState(null); // {id, title, category, description}
  const [cloningId, setCloningId] = useState(null);

  // All templates (built-in + custom) for the predefined section
  const { data: allTemplates = [] } = useQuery({
    queryKey: ['canvas-templates'],
    queryFn: async () => {
      const r = await axios.get('/api/canvas/templates');
      return r.data;
    },
    staleTime: 10 * 60_000,
  });
  const builtinNonBlank = useMemo(
    () => allTemplates.filter(t => t.id?.startsWith('__builtin_') && !t.id.includes('blank')),
    [allTemplates]
  );

  const { data: templates = [], isLoading } = useQuery({
    queryKey: ['admin-canvas-templates'],
    queryFn: async () => {
      const token = localStorage.getItem('admin_token');
      const r = await axios.get('/api/admin/canvas/templates', {
        headers: { Authorization: `Bearer ${token}` },
      });
      return r.data;
    },
    staleTime: 60_000,
  });

  const deleteMutation = useMutation({
    mutationFn: async (id) => {
      const token = localStorage.getItem('admin_token');
      await axios.delete(`/api/admin/canvas/templates/${id}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
    },
    onSuccess: () => {
      toast.success('Template șters');
      queryClient.invalidateQueries({ queryKey: ['admin-canvas-templates'] });
      queryClient.invalidateQueries({ queryKey: ['canvas-templates'] });
    },
    onError: () => toast.error('Eroare la ștergere'),
  });

  const cloneBuiltinMutation = useMutation({
    mutationFn: async (tpl) => {
      const token = localStorage.getItem('admin_token');
      const r = await axios.post('/api/admin/canvas/templates', {
        title: tpl.title,
        category: tpl.category || 'Prezentare',
        description: tpl.description || '',
        width: tpl.width,
        height: tpl.height,
        canvas_json: typeof tpl.canvas_json === 'string' ? tpl.canvas_json : JSON.stringify(tpl.canvas_json),
      }, { headers: { Authorization: `Bearer ${token}` } });
      return r.data;
    },
    onSuccess: (data) => {
      toast.success('Copie creată! Deschide editorul să modifici design-ul.');
      setCloningId(null);
      queryClient.invalidateQueries({ queryKey: ['admin-canvas-templates'] });
      queryClient.invalidateQueries({ queryKey: ['canvas-templates'] });
      navigate(`/CanvasEditor?id=${data.id}&returnTo=${encodeURIComponent('/AdminDashboard?tab=processes')}`);
    },
    onError: () => { toast.error('Eroare la clonare'); setCloningId(null); },
  });

  const updateMetaMutation = useMutation({
    mutationFn: async ({ id, category, description }) => {
      const token = localStorage.getItem('admin_token');
      await axios.put(`/api/admin/canvas/projects/${id}/template`,

        { is_template: true, category, description },
        { headers: { Authorization: `Bearer ${token}` } }
      );
    },
    onSuccess: () => {
      toast.success('Template actualizat');
      setEditMeta(null);
      queryClient.invalidateQueries({ queryKey: ['admin-canvas-templates'] });
      queryClient.invalidateQueries({ queryKey: ['canvas-templates'] });
    },
    onError: () => toast.error('Eroare la actualizare'),
  });

  return (
    <div className="space-y-6">

      {/* ─── Templates predefinite ─── */}
      {builtinNonBlank.length > 0 && (
        <div className="space-y-3">
          <div>
            <p className="text-sm font-semibold text-slate-700">Templates predefinite</p>
            <p className="text-xs text-slate-400 mt-0.5">
              Template-uri built-in din Design Studio. Apasă „Editează” pentru a crea o copie editabilă în baza de date.
            </p>
          </div>
          <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gridAutoRows: '210px' }}>
            {builtinNonBlank.map(tpl => (
              <BuiltinTemplateCard
                key={tpl.id}
                tpl={tpl}
                isCloning={cloningId === tpl.id}
                onCloneAndEdit={() => {
                  setCloningId(tpl.id);
                  cloneBuiltinMutation.mutate(tpl);
                }}
              />
            ))}
          </div>
          <hr className="border-slate-200" />
        </div>
      )}

      {/* ─── Templates personalizate ─── */}
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-semibold text-slate-700">Templates personalizate</p>
          <p className="text-xs text-slate-400 mt-0.5">
            Creează template-uri cu design propriu. Utilizatorii le vor vedea în galeria de template-uri.
          </p>
        </div>
        <Button
          onClick={() => setCreateOpen(true)}
          className="bg-violet-600 hover:bg-violet-700 text-white gap-2"
          size="sm"
        >
          <Plus className="w-4 h-4" />
          Template nou
        </Button>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="w-5 h-5 animate-spin text-violet-500" />
        </div>
      ) : templates.length === 0 ? (
        <div className="border-2 border-dashed border-slate-200 rounded-xl p-10 text-center">
          <LayoutTemplate className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <p className="text-sm font-medium text-slate-500">Niciun template custom</p>
          <p className="text-xs text-slate-400 mt-1">Creează primul template apăsând butonul de mai sus.</p>
        </div>
      ) : (
        <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(210px, 1fr))', gridAutoRows: '220px' }}>
          {templates.map(tpl => (
            <TemplateAdminCard
              key={tpl.id}
              tpl={tpl}
              onDelete={() => deleteMutation.mutate(tpl.id)}
              onEditMeta={() => setEditMeta({ id: tpl.id, title: tpl.title, category: tpl.category || 'Prezentare', description: tpl.description || '' })}
            />
          ))}
        </div>
      )}

      {/* Create dialog */}
      <CreateTemplateDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={() => {
          setCreateOpen(false);
          queryClient.invalidateQueries({ queryKey: ['admin-canvas-templates'] });
          queryClient.invalidateQueries({ queryKey: ['canvas-templates'] });
        }}
      />

      {/* Edit meta dialog */}
      {editMeta && (
        <Dialog open onOpenChange={() => setEditMeta(null)}>
          <DialogContent className="max-w-sm" aria-describedby={undefined}>
            <DialogHeader>
              <DialogTitle>Editează metadata template</DialogTitle>
            </DialogHeader>
            <div className="space-y-3 py-1">
              <div>
                <Label className="text-xs">Categorie</Label>
                <Select
                  value={editMeta.category}
                  onValueChange={v => setEditMeta(m => ({ ...m, category: v }))}
                >
                  <SelectTrigger className="mt-1 h-9">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {CATEGORIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs">Descriere (opțional)</Label>
                <Input
                  value={editMeta.description}
                  onChange={e => setEditMeta(m => ({ ...m, description: e.target.value }))}
                  placeholder="Scurtă descriere..."
                  className="mt-1 h-9 text-sm"
                />
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" size="sm" onClick={() => setEditMeta(null)}>Anulează</Button>
              <Button
                size="sm"
                className="bg-violet-600 hover:bg-violet-700 text-white"
                disabled={updateMetaMutation.isPending}
                onClick={() => updateMetaMutation.mutate(editMeta)}
              >
                {updateMetaMutation.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : <Save className="w-3 h-3" />}
                Salvează
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}

// ---- TemplateAdminCard — full-bleed preview for ALL aspect ratios
// Portrait (ar < 0.75) spans 2 grid rows; landscape/square spans 1.
function TemplateAdminCard({ tpl, onDelete, onEditMeta }) {
  const confirm = useConfirm(); // confirmări distructive partajate (AlertDialog, nu window.confirm)
  const CATEGORY_COLORS = {
    'Prezentare': 'bg-violet-100 text-violet-700',
    'Social Media': 'bg-pink-100 text-pink-700',
    'Document': 'bg-blue-100 text-blue-700',
    'Banner': 'bg-cyan-100 text-cyan-700',
    'Business': 'bg-amber-100 text-amber-700',
    'Flyer': 'bg-rose-100 text-rose-700',
  };
  const catColor = CATEGORY_COLORS[tpl.category] || 'bg-slate-100 text-slate-700';
  const ar = tpl.width / tpl.height;
  const isPortrait = ar < 0.75;
  const isLandscape = ar > 1.3;

  return (
    <div
      className="relative border border-slate-200 rounded-xl overflow-hidden bg-slate-900 hover:border-violet-300 hover:shadow-md transition-all"
      style={{ gridRow: isPortrait ? 'span 2' : 'span 1', gridColumn: isLandscape ? 'span 2' : 'span 1' }}
    >
      {/* Full-bleed canvas or thumbnail */}
      <div className="absolute inset-0">
        {tpl.thumbnail_url
          ? <img src={tpl.thumbnail_url} alt={tpl.title} className="w-full h-full object-cover" />
          : <MiniCanvasPreview tpl={tpl} fill />
        }
      </div>
      {/* Bottom gradient overlay */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/85 via-black/50 to-transparent pt-10 pb-3 px-3 flex flex-col gap-1.5">
        <p className="text-white text-sm font-bold truncate leading-tight">{tpl.title}</p>
        <p className="text-white/60 text-[11px]">{tpl.width}×{tpl.height}px</p>
        <div className="flex gap-2 mt-1">
          <EditDesignButton tplId={tpl.id} />
          <button
            onClick={onEditMeta}
            className="p-1.5 text-white/60 hover:text-white hover:bg-white/20 rounded-lg transition-colors"
            title="Editează categorie/descriere"
          >
            <Info className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={async () => { if (await confirm({ title: 'Ștergi template-ul?', description: tpl.title, confirmText: 'Șterge' })) onDelete(); }}
            className="p-1.5 text-white/60 hover:text-red-300 hover:bg-red-500/20 rounded-lg transition-colors"
            title="Șterge template"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
      {/* Category badge */}
      <Badge className={cn('absolute top-2 left-2 text-[10px] px-1.5 py-0.5 font-medium', catColor)}>
        {tpl.category || 'General'}
      </Badge>
    </div>
  );
}

// ---- CreateTemplateDialog
function EditDesignButton({ tplId }) {
  const nav = useNavigate();
  return (
    <button
      onClick={() => nav(`/CanvasEditor?id=${tplId}&returnTo=${encodeURIComponent('/AdminDashboard?tab=processes')}`)}
      className="flex-1 flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium bg-white/20 hover:bg-white/30 text-white rounded-lg transition-colors backdrop-blur-sm"
    >
      <Pencil className="w-3 h-3" /> Editează design
    </button>
  );
}

function CreateTemplateDialog({ open, onClose, onCreated }) {
  const navigate = useNavigate();
  const [title, setTitle] = useState('Template nou');
  const [category, setCategory] = useState('Prezentare');
  const [description, setDescription] = useState('');
  const [presetIdx, setPresetIdx] = useState(0);
  const [customW, setCustomW] = useState(1280);
  const [customH, setCustomH] = useState(720);

  const isCustom = PRESETS[presetIdx].w === null;
  const finalW = isCustom ? Number(customW) : PRESETS[presetIdx].w;
  const finalH = isCustom ? Number(customH) : PRESETS[presetIdx].h;

  const createMutation = useMutation({
    mutationFn: async () => {
      const token = localStorage.getItem('admin_token');
      const r = await axios.post('/api/admin/canvas/templates', {
        title, category, description,
        width: finalW, height: finalH,
      }, { headers: { Authorization: `Bearer ${token}` } });
      return r.data;
    },
    onSuccess: (data) => {
      toast.success('Template creat! Acum poți adăuga design-ul.');
      onCreated();
      navigate(`/CanvasEditor?id=${data.id}&returnTo=${encodeURIComponent('/AdminDashboard?tab=processes')}`);
    },
    onError: () => toast.error('Eroare la creare'),
  });

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md" aria-describedby={undefined}>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <LayoutTemplate className="w-5 h-5 text-violet-600" />
            Template nou
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-4 py-2">
          <div>
            <Label className="text-xs">Titlu template</Label>
            <Input
              value={title}
              onChange={e => setTitle(e.target.value)}
              placeholder="Template nou"
              className="mt-1"
              autoFocus
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-xs">Categorie</Label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger className="mt-1 h-9">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs">Format</Label>
              <Select value={String(presetIdx)} onValueChange={v => setPresetIdx(Number(v))}>
                <SelectTrigger className="mt-1 h-9">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {PRESETS.map((p, i) => (
                    <SelectItem key={i} value={String(i)}>
                      {p.label}{p.w ? ` (${p.w}×${p.h})` : ''}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          {isCustom && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Lățime (px)</Label>
                <Input type="number" min={100} max={5000} value={customW}
                  onChange={e => setCustomW(e.target.value)} className="mt-1 h-9" />
              </div>
              <div>
                <Label className="text-xs">Înălțime (px)</Label>
                <Input type="number" min={100} max={5000} value={customH}
                  onChange={e => setCustomH(e.target.value)} className="mt-1 h-9" />
              </div>
            </div>
          )}
          <div>
            <Label className="text-xs">Descriere (opțional)</Label>
            <Input
              value={description}
              onChange={e => setDescription(e.target.value)}
              placeholder="Scurtă descriere pentru utilizatori..."
              className="mt-1"
            />
          </div>
          <div className="bg-violet-50 rounded-lg p-3 text-xs text-violet-700 flex items-start gap-2">
            <Info className="w-4 h-4 mt-0.5 shrink-0" />
            <span>
              După creare vei fi direcționat în editor să adaugi design-ul.
              Template-ul va apărea în galeria utilizatorilor după salvare.
            </span>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={createMutation.isPending}>Anulează</Button>
          <Button
            onClick={() => createMutation.mutate()}
            disabled={createMutation.isPending || !title.trim()}
            className="bg-violet-600 hover:bg-violet-700 text-white gap-2"
          >
            {createMutation.isPending
              ? <Loader2 className="w-4 h-4 animate-spin" />
              : <Plus className="w-4 h-4" />}
            Creează și deschide editorul
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}