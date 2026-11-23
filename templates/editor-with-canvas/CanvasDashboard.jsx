import React, { useState, useEffect, useMemo, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import apiClient from '@/api/apiClient';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription,
} from '@/components/ui/dialog';
import { VisuallyHidden } from '@radix-ui/react-visually-hidden';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { toast } from 'sonner';
import {
  Plus, Search, MoreVertical, Pencil, Trash2, Share2, Copy,
  Eye, Edit3, Users, Palette, ArrowLeft, Loader2,
  LayoutTemplate, FileText, Megaphone, Briefcase,
  Instagram, Globe, Sparkles, ChevronRight, FolderOpen,
} from 'lucide-react';
import EmptyStateShared from '@/components/ui/EmptyState';

// ------------------------------------------------------------------ helpers
function getProjectUser() {
  try {
    const raw = localStorage.getItem('admin_user');
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

const canvasApi = {
  list:      () => apiClient.get('/api/canvas/projects').then(r => r.data),
  templates: () => apiClient.get('/api/canvas/templates').then(r => r.data),
  create:    (body) => apiClient.post('/api/canvas/projects', body).then(r => r.data),
  delete:    (id) => apiClient.delete(`/api/canvas/projects/${id}`).then(r => r.data),
  share:     (id, body) => apiClient.post(`/api/canvas/projects/${id}/share`, body).then(r => r.data),
  revoke:    (id, email) => apiClient.delete(`/api/canvas/projects/${id}/share/${encodeURIComponent(email)}`).then(r => r.data),
  clone:     (id) => apiClient.post(`/api/canvas/projects/${id}/clone`).then(r => r.data),
  config:    () => apiClient.get('/api/canvas/config').then(r => r.data),
};

// ---- category config for templates gallery
const CATEGORY_CONFIG = {
  'Toate':       { icon: LayoutTemplate, color: 'text-slate-600 bg-slate-100' },
  'Prezentare':  { icon: FileText,       color: 'text-violet-600 bg-violet-50' },
  'Social Media':{ icon: Instagram,      color: 'text-pink-600 bg-pink-50' },
  'Document':    { icon: FileText,       color: 'text-blue-600 bg-blue-50' },
  'Banner':      { icon: Globe,          color: 'text-cyan-600 bg-cyan-50' },
  'Business':    { icon: Briefcase,      color: 'text-amber-600 bg-amber-50' },
  'Flyer':       { icon: Megaphone,      color: 'text-rose-600 bg-rose-50' },
};

// CSS preview backgrounds per template id
const TEMPLATE_PREVIEWS = {
  '__builtin_blank_16_9':   'bg-white border-2 border-dashed border-slate-300',
  '__builtin_blank_a4':     'bg-white border-2 border-dashed border-slate-300',
  '__builtin_blank_square': 'bg-white border-2 border-dashed border-slate-300',
  '__builtin_blank_banner': 'bg-white border-2 border-dashed border-slate-300',
  '__builtin_prez_modern':  'bg-gradient-to-br from-indigo-600 to-violet-700',
  '__builtin_prez_slide_corp': 'bg-slate-50 border border-slate-200',
  '__builtin_business_card':'bg-slate-900',
  '__builtin_social_post':  'bg-gradient-to-br from-fuchsia-50 to-violet-100',
  '__builtin_story_ig':     'bg-gradient-to-b from-indigo-900 to-purple-900',
  '__builtin_banner_web':   'bg-gradient-to-r from-sky-400 to-blue-600',
  '__builtin_flyer_promo':  'bg-gradient-to-br from-amber-400 to-red-500',
  '__builtin_certificat':   'bg-yellow-50 border border-yellow-300',
  '__builtin_infografic':   'bg-sky-50 border border-sky-100',
};

const PERMISSION_LABELS = {
  view:  { label: 'Vizualizare', icon: Eye,   color: 'text-blue-600 bg-blue-50 border-blue-200' },
  edit:  { label: 'Editare',     icon: Edit3, color: 'text-green-600 bg-green-50 border-green-200' },
  clone: { label: 'Clonare',     icon: Copy,  color: 'text-teal-600 bg-teal-50 border-teal-200' },
};

// ------------------------------------------------------------------ useCanvasPreview
// Extracts background + simple visual info from canvas_json for a reliable CSS preview
function useCanvasPreview(canvasJson, width, height) {
  return useMemo(() => {
    if (!canvasJson) return null;
    let bg = '#f8fafc';
    let hasText = false;
    let hasImage = false;
    let hasShapes = false;
    let pageCount = 1;
    try {
      const json = typeof canvasJson === 'string' ? JSON.parse(canvasJson) : canvasJson;
      // Handle multi-page format: use first page's JSON
      let pageJson = json;
      if (json.pages && Array.isArray(json.pages) && json.pages.length > 0) {
        pageCount = json.pages.length;
        const firstPage = json.pages[0];
        pageJson = firstPage.json
          ? (typeof firstPage.json === 'string' ? JSON.parse(firstPage.json) : firstPage.json)
          : json;
      }
      if (pageJson.background) bg = pageJson.background;
      if (pageJson.objects && Array.isArray(pageJson.objects)) {
        for (const o of pageJson.objects) {
          if (o.type === 'text' || o.type === 'textbox' || o.type === 'i-text') hasText = true;
          if (o.type === 'image') hasImage = true;
          if (['rect', 'circle', 'triangle', 'polygon', 'path'].includes(o.type)) hasShapes = true;
        }
      }
    } catch { /* ignore */ }
    const ratio = (width || 800) / (height || 600);
    return { bg, ratio: Math.min(Math.max(ratio, 0.3), 3), hasText, hasImage, hasShapes, pageCount };
  }, [canvasJson, width, height]);
}

// ------------------------------------------------------------------ CanvasMiniPreview
function CanvasMiniPreview({ preview, title, width, height }) {
  if (!preview) return (
    <div className="flex flex-col items-center gap-2 text-cyan-300">
      <Palette className="w-12 h-12" />
      <span className="text-xs text-slate-400">Fără preview</span>
    </div>
  );

  const isLight = preview.bg === '#ffffff' || preview.bg === '#fff' || preview.bg === 'white' || preview.bg === '#f8fafc' || preview.bg === '#f1f5f9';
  const borderColor = isLight ? 'border-slate-200' : 'border-white/20';

  return (
    <div className="w-full h-full relative overflow-hidden flex items-center justify-center p-2"
         style={{ background: preview.bg }}>
      <div
        className={`w-full h-full relative rounded-lg border ${borderColor} overflow-hidden shadow-sm`}
        style={{ aspectRatio: `${preview.ratio}` }}
      >
        {/* Decorative shapes */}
        {preview.hasShapes && (
          <div className="absolute top-[12%] left-[12%] w-[18%] h-[18%] rounded-full bg-current opacity-20" />
        )}
        {preview.hasImage && (
          <div className="absolute top-[8%] right-[8%] w-[28%] h-[32%] rounded-md bg-current opacity-15 border border-current border-opacity-20" />
        )}
        {preview.hasText && (
          <>
            <div className="absolute bottom-[28%] left-[8%] right-[8%] h-[10%] rounded bg-current opacity-25" />
            <div className="absolute bottom-[14%] left-[8%] right-[35%] h-[8%] rounded bg-current opacity-15" />
          </>
        )}
        {/* Center label with dimensions */}
        <div className="absolute inset-0 flex items-center justify-center">
          <span className={`text-[10px] font-semibold px-2 py-1 rounded-md ${isLight ? 'bg-slate-100 text-slate-500' : 'bg-white/20 text-white/80'}`}>
            {width}×{height}
          </span>
        </div>
      </div>
      {/* Page count badge */}
      {preview.pageCount > 1 && (
        <div className="absolute bottom-2 left-2">
          <span className={`text-[9px] font-semibold px-1.5 py-0.5 rounded ${isLight ? 'bg-slate-700 text-white' : 'bg-white/30 text-white'}`}>
            {preview.pageCount} pag.
          </span>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ ProjectFabricPreview
// Renders canvas_json via Fabric.js scaled to COVER the card, centered.
// Uses ResizeObserver so canvas renders only after the container has real dimensions.
function ProjectFabricPreview({ project }) {
  const outerRef = useRef(null);
  const innerRef = useRef(null);
  const fcRef = useRef(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!project?.canvas_json || !outerRef.current || !innerRef.current) return;
    let alive = true;
    let rendered = false;

    const doRender = (cw, ch) => {
      if (!alive || rendered || !innerRef.current) return;
      rendered = true;
      setReady(false);
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
      innerRef.current.innerHTML = '';

      const dpr = window.devicePixelRatio || 1;
      const scale = Math.max(cw / project.width, ch / project.height);
      const w = Math.round(project.width * scale);
      const h = Math.round(project.height * scale);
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
          const raw = typeof project.canvas_json === 'string' ? JSON.parse(project.canvas_json) : project.canvas_json;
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
    // Try immediately in case already sized
    const cw = outerRef.current.clientWidth;
    const ch = outerRef.current.clientHeight;
    if (cw > 10 && ch > 10) doRender(cw, ch);
    // rAF retry: catches layout that settles one frame after mount (dialog animation, etc.)
    const rafId = requestAnimationFrame(() => {
      if (!rendered && outerRef.current) {
        const cw2 = outerRef.current.clientWidth;
        const ch2 = outerRef.current.clientHeight;
        if (cw2 > 10 && ch2 > 10) doRender(cw2, ch2);
      }
    });

    return () => {
      alive = false;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
    };
   
  }, [project]);

  return (
    <div ref={outerRef} className="w-full h-full relative overflow-hidden bg-slate-800">
      <div
        ref={innerRef}
        className="absolute"
        style={{ lineHeight: 0, top: '50%', left: '50%', transform: 'translate(-50%, -50%)' }}
      />
      {!ready && (
        <div className="absolute inset-0 flex items-center justify-center">
          <Loader2 className="w-5 h-5 animate-spin text-slate-600" />
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ ProjectCard
function ProjectCard({ project, currentUser, onOpen, onDelete, onShare, onClone }) {
  const isOwner = project.is_owner;
  const sharedPerm = project.shared_permission;
  const canEdit = isOwner || sharedPerm === 'edit';
  const canClone = isOwner || sharedPerm === 'clone' || sharedPerm === 'edit';
  const ar = project.width / project.height;
  const isPortrait = ar < 0.75;
  const isLandscape = ar > 1.3;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95 }}
      transition={{ type: 'spring', stiffness: 400, damping: 28 }}
      className="relative border border-slate-700 rounded-xl overflow-hidden bg-slate-900 hover:border-cyan-400 hover:shadow-xl transition-all cursor-pointer group"
      style={{ gridRow: isPortrait ? 'span 2' : 'span 1', gridColumn: isLandscape ? 'span 2' : 'span 1' }}
      onClick={() => onOpen(project)}
    >
      {/* Full-bleed preview */}
      <div className="absolute inset-0">
        {project.thumbnail_url
          ? <img
              src={`${project.thumbnail_url}?t=${project.updated_date || Date.now()}`}
              alt={project.title}
              className="w-full h-full object-cover"
              onError={e => { e.target.style.display = 'none'; }}
            />
          : <ProjectFabricPreview project={project} />
        }
      </div>

      {/* Bottom gradient overlay */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/85 via-black/50 to-transparent pt-10 pb-3 px-3">
        <p className="text-white text-sm font-bold truncate leading-tight">{project.title}</p>
        <p className="text-white/60 text-[11px] mt-0.5">
          {project.width}×{project.height}px · {new Date(project.updated_date).toLocaleDateString('ro-RO')}
        </p>
        <div className="flex items-center gap-1.5 mt-2">
          <button
            onClick={e => { e.stopPropagation(); onOpen(project); }}
            className="flex-1 flex items-center justify-center gap-1.5 py-1.5 text-xs font-medium bg-white/20 hover:bg-white/30 text-white rounded-lg transition-colors backdrop-blur-sm touch-manipulation"
          >
            {canEdit ? <Pencil className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
            {canEdit ? 'Editează' : 'Vizualizează'}
          </button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                onClick={e => e.stopPropagation()}
                className="p-1.5 text-white/60 hover:text-white hover:bg-white/20 rounded-lg transition-colors touch-manipulation"
                aria-label="Mai multe acțiuni"
              >
                <MoreVertical className="w-4 h-4" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-44">
              {canClone && (
                <DropdownMenuItem onClick={e => { e.stopPropagation(); onClone(project); }}>
                  <Copy className="w-4 h-4 mr-2" /> Clonează
                </DropdownMenuItem>
              )}
              {isOwner && (
                <>
                  <DropdownMenuItem onClick={e => { e.stopPropagation(); onShare(project); }}>
                    <Share2 className="w-4 h-4 mr-2" /> Distribuie
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    className="text-red-600 focus:text-red-600"
                    onClick={e => { e.stopPropagation(); onDelete(project); }}
                  >
                    <Trash2 className="w-4 h-4 mr-2" /> Șterge
                  </DropdownMenuItem>
                </>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {/* Shared badge */}
      {!isOwner && (
        <Badge className="absolute top-2 left-2 text-xs bg-amber-100 text-amber-700 border border-amber-300 gap-1">
          <Users className="w-3 h-3" />
          {project.shared_by_name || project.shared_by_email}
        </Badge>
      )}
    </motion.div>
  );
}

// ------------------------------------------------------------------ TemplateFabricPreview
// Uses CONTAIN scaling (Math.min) so the full template is always visible, centered on dark bg.
// Uses ResizeObserver so canvas renders only after the container has real dimensions.
function TemplateFabricPreview({ tpl }) {
  const outerRef = useRef(null);
  const innerRef = useRef(null);
  const fcRef = useRef(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!tpl?.canvas_json || !outerRef.current || !innerRef.current) return;
    let alive = true;
    let rendered = false;

    const doRender = (cw, ch) => {
      if (!alive || rendered || !innerRef.current) return;
      rendered = true;
      setReady(false);
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
      innerRef.current.innerHTML = '';

      const dpr = window.devicePixelRatio || 1;
      const scale = Math.min(cw / tpl.width, ch / tpl.height);
      if (scale <= 0) return;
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
    // Try immediately in case already sized
    const cw = outerRef.current.clientWidth;
    const ch = outerRef.current.clientHeight;
    if (cw > 10 && ch > 10) doRender(cw, ch);
    // rAF retry: catches layout that settles one frame after mount
    const rafId = requestAnimationFrame(() => {
      if (!rendered && outerRef.current) {
        const cw2 = outerRef.current.clientWidth;
        const ch2 = outerRef.current.clientHeight;
        if (cw2 > 10 && ch2 > 10) doRender(cw2, ch2);
      }
    });

    return () => {
      alive = false;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
    };
   
  }, [tpl]);

  return (
    <div ref={outerRef} className="w-full h-full relative overflow-hidden bg-slate-800 dark:bg-slate-900 flex items-center justify-center">
      <div ref={innerRef} style={{ lineHeight: 0, flexShrink: 0 }} />
      {!ready && (
        <div className="absolute inset-0 flex items-center justify-center">
          <Loader2 className="w-5 h-5 animate-spin text-slate-400" />
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ TemplateCard
function TemplateCard({ tpl, onSelect }) {
  const isBlank = tpl.id.includes('blank');
  const ar = tpl.width / tpl.height;
  const isPortrait = ar < 0.75;
  const isLandscape = ar > 1.3;
  const fallbackBg = TEMPLATE_PREVIEWS[tpl?.id] || 'bg-gradient-to-br from-cyan-100 to-teal-100 dark:from-cyan-950/40 dark:to-teal-950/40';

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ type: 'spring', stiffness: 400, damping: 28 }}
      className="relative border border-slate-700 rounded-xl overflow-hidden bg-slate-800 hover:border-cyan-400 hover:shadow-lg transition-all cursor-pointer group"
      style={{ gridRow: isPortrait ? 'span 2' : 'span 1', gridColumn: isLandscape ? 'span 2' : 'span 1' }}
      onClick={() => onSelect(tpl)}
    >
      {/* Full preview */}
      <div className="absolute inset-0">
        {isBlank ? (
          <div className={cn('w-full h-full flex flex-col items-center justify-center gap-2 text-slate-400 dark:text-slate-500', fallbackBg)}>
            <svg className="w-10 h-10 opacity-30" fill="none" stroke="currentColor" strokeWidth={1.5} viewBox="0 0 24 24">
              <rect x="3" y="3" width="18" height="18" rx="2"/>
            </svg>
            <span className="text-sm font-medium">Canvas gol</span>
          </div>
        ) : tpl.thumbnail_url ? (
          <img src={tpl.thumbnail_url} alt={tpl.title} className="w-full h-full object-contain bg-slate-800 dark:bg-slate-900" />
        ) : (
          <TemplateFabricPreview tpl={tpl} />
        )}
      </div>

      {/* Hover overlay */}
      <div className="absolute inset-0 bg-black/0 group-hover:bg-black/25 transition-colors pointer-events-none" />

      {/* Bottom gradient overlay */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/90 via-black/50 to-transparent pt-8 pb-2 px-2.5">
        <p className="text-white text-xs font-bold truncate leading-tight">{tpl.title}</p>
        <p className="text-white/50 text-[10px] mt-0.5">{tpl.width}×{tpl.height}px</p>
      </div>
    </motion.div>
  );
}

// ------------------------------------------------------------------ TemplateCanvasPreview
// Renders the first page of canvas_json via Fabric.js, scaled to fit inside maxH.
// If tpl.thumbnail_url exists, shows the image instead (no Fabric.js needed).
// compact=true hides the size badge (used inside gallery cards where size is shown below).
function TemplateCanvasPreview({ tpl, maxH = 220, compact = false }) {
  const outerRef = useRef(null);
  const innerRef = useRef(null);
  const fcRef = useRef(null);
  const isBlank = !!tpl?.id?.includes('blank');
  const hasThumbnail = !isBlank && !!tpl?.thumbnail_url;

  // Calculate display dims immediately (estimate w=420 — updated after mount)
  const calcDims = (cw) => {
    if (!tpl) return null;
    const scale = Math.min(cw / tpl.width, maxH / tpl.height);
    return { w: Math.round(tpl.width * scale), h: Math.round(tpl.height * scale), scale };
  };
  const [dims, setDims] = useState(() => calcDims(420));
  const [ready, setReady] = useState(false);

  // Remeasure with actual container width
  useEffect(() => {
    if (!outerRef.current || !tpl) return;
    const cw = outerRef.current.clientWidth || 420;
    setDims(calcDims(cw));
   
  }, [tpl]);

  // Render canvas_json via Fabric.js (skip when thumbnail available or blank)
  useEffect(() => {
    if (!dims || isBlank || hasThumbnail || !tpl?.canvas_json || !innerRef.current) return;
    let alive = true;
    setReady(false);

    if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
    innerRef.current.innerHTML = '';

    const { w, h, scale } = dims;
    const el = document.createElement('canvas');
    el.width = w;
    el.height = h;
    innerRef.current.appendChild(el);

    (async () => {
      try {
        const mod = await import('fabric');
        if (!alive) return;
        const fabric = mod.fabric || mod.default || mod;

        const fc = new fabric.StaticCanvas(el, { width: w, height: h });
        fcRef.current = fc;
        fc.setZoom(scale);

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
      } catch { /* keep gradient fallback */ }
    })();

    return () => {
      alive = false;
      if (fcRef.current) { try { fcRef.current.dispose(); } catch {} fcRef.current = null; }
    };
  }, [dims, tpl, isBlank, hasThumbnail]);

  const fallbackBg = TEMPLATE_PREVIEWS[tpl?.id] || 'bg-gradient-to-br from-cyan-100 to-teal-100 dark:from-cyan-950/40 dark:to-teal-950/40';
  const wrapH = dims?.h ?? maxH;

  return (
    <div
      ref={outerRef}
      className={cn(
        'w-full flex items-center justify-center relative overflow-hidden',
        !hasThumbnail && (!ready || isBlank) && fallbackBg,
      )}
      style={{ height: wrapH, minHeight: 80 }}
    >
      {hasThumbnail && (
        <img
          src={tpl.thumbnail_url}
          alt={tpl.title}
          className="absolute inset-0 w-full h-full object-cover"
          onLoad={() => setReady(true)}
        />
      )}
      <div ref={innerRef} style={{ lineHeight: 0, flexShrink: 0 }} />
      {!hasThumbnail && !ready && !isBlank && dims && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <Loader2 className="w-5 h-5 animate-spin text-slate-400/60" />
        </div>
      )}
      {isBlank && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-slate-400 dark:text-slate-500 select-none">
          <svg className="w-10 h-10 opacity-20" fill="none" stroke="currentColor" strokeWidth={1.5} viewBox="0 0 24 24">
            <rect x="3" y="3" width="18" height="18" rx="2"/>
          </svg>
          <span className="text-sm font-medium">Canvas gol</span>
        </div>
      )}
      {!compact && (
        <div className="absolute bottom-2 right-2 bg-black/40 text-white text-[10px] font-medium px-2 py-0.5 rounded-full pointer-events-none">
          {tpl?.width}×{tpl?.height}
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ NewProjectModal (templates gallery)
function NewProjectModal({ open, onClose, onCreate, loading, initialTemplate }) {
  const [step, setStep] = useState('gallery'); // 'gallery' | 'name'
  const [selectedTpl, setSelectedTpl] = useState(null);
  const [title, setTitle] = useState('');

  // Pre-select template coming from quick-start strip
  useEffect(() => {
    if (open && initialTemplate) {
      setSelectedTpl(initialTemplate);
      setTitle(initialTemplate.id.includes('blank') ? 'Proiect fără titlu' : initialTemplate.title);
      setStep('name');
    } else if (!open) {
      setStep('gallery');
      setSelectedTpl(null);
      setTitle('');
    }
  }, [open, initialTemplate]);
  const [category, setCategory] = useState('Toate');
  const [search, setSearch] = useState('');

  const { data: templates = [], isLoading: tplLoading } = useQuery({
    queryKey: ['canvas-templates'],
    queryFn: canvasApi.templates,
    staleTime: 10 * 60_000,
    enabled: open,
  });

  const categories = useMemo(() => {
    const cats = ['Toate', ...new Set(templates.map(t => t.category).filter(Boolean))];
    return cats;
  }, [templates]);

  const filtered = useMemo(() => {
    return templates.filter(t => {
      const matchCat = category === 'Toate' || t.category === category;
      const matchSearch = !search || t.title.toLowerCase().includes(search.toLowerCase()) ||
        (t.description || '').toLowerCase().includes(search.toLowerCase());
      return matchCat && matchSearch;
    });
  }, [templates, category, search]);

  const handleSelectTemplate = (tpl) => {
    setSelectedTpl(tpl);
    setTitle(tpl.id.includes('blank') ? 'Proiect fără titlu' : tpl.title);
    setStep('name');
  };

  const handleCreate = () => {
    if (!title.trim() || !selectedTpl) return;
    onCreate({
      title: title.trim(),
      width: selectedTpl.width,
      height: selectedTpl.height,
      canvas_json: selectedTpl.canvas_json,
    });
  };

  const handleClose = () => {
    setStep('gallery');
    setSelectedTpl(null);
    setTitle('');
    setSearch('');
    setCategory('Toate');
    onClose();
  };

  // Narrow the naming-step dialog to fit the preview with minimal white margins
  const namingMaxWidth = step === 'name' && selectedTpl
    ? Math.min(Math.max(Math.round(selectedTpl.width * 220 / selectedTpl.height) + 96, 360), 700) + 'px'
    : undefined;

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent
        className={cn('w-full p-0 overflow-hidden', step === 'gallery' && 'max-w-5xl')}
        style={{ maxHeight: '90vh', ...(namingMaxWidth ? { maxWidth: namingMaxWidth } : {}) }}
        aria-describedby={undefined}
      >
        {step === 'gallery' ? (
          <div className="flex flex-col h-full" style={{ maxHeight: '90vh' }}>
            {/* VisuallyHidden title for a11y (Radix requires DialogTitle) */}
            <VisuallyHidden>
              <DialogTitle>Alege un template</DialogTitle>
              <DialogDescription>Selectează un template pentru noul tău proiect sau pornește de la un canvas gol.</DialogDescription>
            </VisuallyHidden>
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-border bg-gradient-to-r from-cyan-50 via-sky-50 to-teal-50 dark:from-cyan-950/60 dark:via-sky-950/60 dark:to-teal-950/60">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-gradient-to-br from-cyan-500 to-teal-600 rounded-xl shadow-md">
                  <LayoutTemplate className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-cyan-50">Alege un template</h2>
                  <p className="text-xs text-slate-500 dark:text-cyan-200/70">Sau pornește de la un canvas gol</p>
                </div>
              </div>
            </div>

            {/* Search + categories */}
            <div className="px-6 py-3 border-b border-border bg-white dark:bg-card flex flex-col sm:flex-row gap-3 items-start sm:items-center">
              <div className="relative flex-1 max-w-sm">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                <Input
                  placeholder="Caută template..."
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  className="pl-9 h-9 text-sm"
                />
              </div>
              <div className="flex gap-2 flex-wrap">
                {categories.map(cat => {
                  const cfg = CATEGORY_CONFIG[cat] || CATEGORY_CONFIG['Toate'];
                  const Icon = cfg.icon;
                  return (
                    <button
                      key={cat}
                      onClick={() => setCategory(cat)}
                      className={cn(
                        'flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium border transition-all',
                        category === cat
                          ? 'bg-cyan-600 text-white border-cyan-600 shadow'
                          : 'bg-white text-slate-600 border-slate-200 hover:border-cyan-300 hover:text-cyan-700'
                      )}
                    >
                      <Icon className="w-3 h-3" />
                      {cat}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Grid */}
            <div className="overflow-y-auto overflow-x-hidden flex-1 px-6 py-5">
              {tplLoading ? (
                <div className="flex items-center justify-center py-16">
                  <Loader2 className="w-7 h-7 animate-spin text-cyan-500" />
                </div>
              ) : (
                <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gridAutoRows: '210px' }}>
                  <AnimatePresence mode="popLayout">
                    {filtered.map(tpl => (
                      <TemplateCard key={tpl.id} tpl={tpl} onSelect={handleSelectTemplate} />
                    ))}
                  </AnimatePresence>
                  {filtered.length === 0 && (
                    <div className="col-span-full">
                      <EmptyStateShared icon={Search} title="Niciun template găsit" description="Modifică filtrul de căutare." />
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ) : (
          // ---- Step 2: name the project
          <div className="p-6 space-y-5">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <button
                  onClick={() => setStep('gallery')}
                  className="p-1 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  <ArrowLeft className="w-4 h-4 text-slate-500" />
                </button>
                <Palette className="w-5 h-5 text-cyan-600" />
                Numește proiectul
              </DialogTitle>
            </DialogHeader>

            {/* Template preview — renders actual canvas_json, height adapts to aspect ratio */}
            {selectedTpl && (
              <div className="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-700 shadow-sm bg-white dark:bg-slate-800">
                <TemplateCanvasPreview tpl={selectedTpl} />
                {/* Info bar */}
                <div className="px-4 py-2.5 bg-white dark:bg-slate-900 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between">
                  <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">{selectedTpl.title}</p>
                  {selectedTpl.category && (
                    <span className="text-xs text-slate-400 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded-full">{selectedTpl.category}</span>
                  )}
                </div>
              </div>
            )}

            <div>
              <Label>Titlu proiect</Label>
              <Input
                value={title}
                onChange={e => setTitle(e.target.value)}
                placeholder="Proiect fără titlu"
                className="mt-1"
                autoFocus
                onKeyDown={e => e.key === 'Enter' && !loading && title.trim() && handleCreate()}
              />
            </div>

            <DialogFooter>
              <Button variant="outline" onClick={() => setStep('gallery')} disabled={loading}>
                Înapoi la templates
              </Button>
              <Button
                onClick={handleCreate}
                disabled={loading || !title.trim()}
                className="bg-cyan-600 hover:bg-cyan-700 text-white"
              >
                {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Plus className="w-4 h-4 mr-2" />}
                Creează proiect
              </Button>
            </DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ------------------------------------------------------------------ ShareDialog
function ShareDialog({ project, open, onClose, onShare, onRevoke }) {
  const [email, setEmail] = useState('');
  const [permission, setPermission] = useState('view');
  const [loading, setLoading] = useState(false);

  const shares = project?.shares || [];

  const handleShare = async () => {
    if (!email.trim()) return;
    setLoading(true);
    try {
      await onShare(project.id, { shared_with_email: email.trim().toLowerCase(), permission });
      setEmail('');
      toast.success('Proiectul a fost distribuit!');
    } catch {
      toast.error('Eroare la distribuire');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Share2 className="w-5 h-5 text-cyan-600" />
            Distribuie „{project?.title}"
          </DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-2">
          {/* Invite */}
          <div className="space-y-2">
            <Label>Email utilizator portal</Label>
            <div className="flex gap-2">
              <Input
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="user@example.com"
                onKeyDown={e => e.key === 'Enter' && handleShare()}
                className="flex-1"
              />
              <Select value={permission} onValueChange={setPermission}>
                <SelectTrigger className="w-32">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="view">Vizualizare</SelectItem>
                  <SelectItem value="edit">Editare</SelectItem>
                  <SelectItem value="clone">Clonare</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Button
              onClick={handleShare}
              disabled={loading || !email.trim()}
              className="w-full bg-cyan-600 hover:bg-cyan-700 text-white"
            >
              {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Share2 className="w-4 h-4 mr-2" />}
              Distribuie
            </Button>
          </div>

          {/* Current shares */}
          {shares.length > 0 && (
            <div>
              <Label className="text-xs text-slate-500 uppercase tracking-wide">Distribuiri active</Label>
              <div className="mt-2 space-y-2 max-h-48 overflow-y-auto">
                {shares.map((s) => {
                  const cfg = PERMISSION_LABELS[s.permission] || PERMISSION_LABELS.view;
                  const Icon = cfg.icon;
                  return (
                    <div key={s.id} className="flex items-center justify-between py-2 px-3 bg-slate-50 rounded-lg border">
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-slate-700 truncate">{s.shared_with_email}</p>
                        <Badge className={cn('text-xs border mt-0.5 gap-1', cfg.color)}>
                          <Icon className="w-3 h-3" />
                          {cfg.label}
                        </Badge>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7 text-red-500 hover:text-red-700 hover:bg-red-50 shrink-0 ml-2"
                        onClick={() => onRevoke(project.id, s.shared_with_email)}
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Închide</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// ------------------------------------------------------------------ CanvasDashboard
export default function CanvasDashboard() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const currentUser = getProjectUser();

  const [search, setSearch] = useState('');
  const [newOpen, setNewOpen] = useState(false);
  const [shareProject, setShareProject] = useState(null);
  const [deleteProject, setDeleteProject] = useState(null);

  // Data fetching
  const { data: config } = useQuery({
    queryKey: ['canvas-config'],
    queryFn: canvasApi.config,
    staleTime: 5 * 60_000,
  });

  const { data: projects = [], isLoading } = useQuery({
    queryKey: ['canvas-projects'],
    queryFn: canvasApi.list,
    staleTime: 30_000,
    enabled: config?.has_access !== false,
  });

  // Mutations
  const createMutation = useMutation({
    mutationFn: canvasApi.create,
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ['canvas-projects'] });
      setNewOpen(false);
      navigate(`/CanvasEditor?id=${project.id}`);
    },
    onError: () => toast.error('Eroare la crearea proiectului'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => canvasApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['canvas-projects'] });
      setDeleteProject(null);
      toast.success('Proiect șters');
    },
    onError: () => toast.error('Eroare la ștergere'),
  });

  const shareMutation = useMutation({
    mutationFn: ({ id, body }) => canvasApi.share(id, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['canvas-projects'] }),
    onError: () => toast.error('Eroare la distribuire'),
  });

  const revokeMutation = useMutation({
    mutationFn: ({ id, email }) => canvasApi.revoke(id, email),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['canvas-projects'] }),
    onError: () => toast.error('Eroare la revocare'),
  });

  const cloneMutation = useMutation({
    mutationFn: (id) => canvasApi.clone(id),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ['canvas-projects'] });
      toast.success('Proiect clonat!');
      navigate(`/CanvasEditor?id=${project.id}`);
    },
    onError: () => toast.error('Eroare la clonare'),
  });

  // Redirect if no access
  useEffect(() => {
    if (config && config.has_access === false) {
      navigate('/ProcessesDashboard');
    }
  }, [config, navigate]);

  const filtered = projects.filter(p =>
    !search || p.title.toLowerCase().includes(search.toLowerCase())
  );

  const ownProjects = filtered.filter(p => p.is_owner);
  const sharedProjects = filtered.filter(p => !p.is_owner);

  const [newInitialTemplate, setNewInitialTemplate] = useState(null);

  const handleShare = (id, body) => shareMutation.mutateAsync({ id, body });
  const handleRevoke = (id, email) => revokeMutation.mutate({ id, email });

  if (config?.has_access === false) return null;

  return (
    <div className="min-h-screen bg-slate-50 overflow-x-hidden">
      {/* ── Sticky top bar ── */}
      <div className="sticky top-0 z-30 bg-white/90 backdrop-blur-lg border-b border-slate-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 sm:py-4">
          <div className="flex items-center gap-3">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => navigate('/ProcessesDashboard')}
              className="h-10 w-10 sm:h-9 sm:w-9 text-slate-500 shrink-0"
              aria-label="Înapoi"
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>

            {/* Search — grows to fill space */}
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
              <Input
                placeholder="Caută proiecte..."
                value={search}
                onChange={e => setSearch(e.target.value)}
                className="pl-9 h-10 sm:h-9 bg-slate-100 border-slate-200 focus:bg-white transition-colors"
              />
            </div>

            {/* Desktop CTA */}
            <Button
              onClick={() => setNewOpen(true)}
              className="hidden sm:inline-flex bg-cyan-600 hover:bg-cyan-700 text-white shadow-md shadow-cyan-200"
            >
              <Plus className="w-4 h-4 mr-2" />
              Proiect nou
            </Button>
          </div>
        </div>
      </div>

      {/* ── Hero banner — aquatic theme ── */}
      <div className="relative overflow-hidden bg-gradient-to-br from-cyan-700 via-teal-600 to-cyan-500 text-white">
        {/* Water glow blobs */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute -top-24 -right-24 w-96 h-96 rounded-full bg-cyan-300/20 blur-3xl" />
          <div className="absolute -bottom-24 -left-24 w-72 h-72 rounded-full bg-teal-200/20 blur-3xl" />
          <div className="absolute top-1/3 left-1/2 w-64 h-64 rounded-full bg-blue-300/10 blur-3xl" />
        </div>
        {/* Floating bubbles */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute bottom-10 left-[8%] w-3 h-3 rounded-full bg-white/20 animate-bounce" style={{ animationDuration: '3s' }} />
          <div className="absolute bottom-16 left-[22%] w-2 h-2 rounded-full bg-white/15 animate-bounce" style={{ animationDuration: '4s', animationDelay: '0.8s' }} />
          <div className="absolute bottom-6 right-[18%] w-4 h-4 rounded-full bg-white/10 animate-bounce" style={{ animationDuration: '3.5s', animationDelay: '0.4s' }} />
          <div className="absolute bottom-20 right-[32%] w-2 h-2 rounded-full bg-white/20 animate-bounce" style={{ animationDuration: '5s', animationDelay: '1.8s' }} />
          <div className="absolute top-8 left-[55%] w-2 h-2 rounded-full bg-white/10 animate-bounce" style={{ animationDuration: '4.5s', animationDelay: '1.2s' }} />
          <div className="absolute top-4 right-[40%] w-3 h-3 rounded-full bg-white/10 animate-bounce" style={{ animationDuration: '3.8s', animationDelay: '2.5s' }} />
        </div>
        {/* SVG wave at bottom */}
        <div className="absolute bottom-0 left-0 right-0 overflow-hidden leading-none">
          <svg viewBox="0 0 1440 40" preserveAspectRatio="none" className="w-full h-8 sm:h-10" style={{ fill: '#f8fafc' }}>
            <path d="M0,20 C240,40 480,0 720,20 C960,40 1200,0 1440,20 L1440,40 L0,40 Z" />
          </svg>
        </div>
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 py-10 sm:py-14 lg:py-16">
          <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-6">
            <div className="max-w-xl">
              <div className="flex items-center gap-2 mb-3">
                <div className="p-1.5 bg-white/20 rounded-lg">
                  <Palette className="w-5 h-5 text-white" />
                </div>
                <span className="text-sm font-medium text-cyan-100 uppercase tracking-wider">Design Studio</span>
              </div>
              <h1 className="text-3xl sm:text-4xl lg:text-5xl font-bold leading-tight">
                Creează design-uri <br className="hidden sm:block" />
                <span className="text-cyan-200">de impact</span>
              </h1>
              <p className="mt-3 text-cyan-100 text-base sm:text-lg max-w-md">
                Prezentări, postere, social media și multe altele — direct în browser.
              </p>
            </div>
            <Button
              onClick={() => setNewOpen(true)}
              className="self-start sm:self-auto bg-white text-cyan-700 hover:bg-cyan-50 shadow-lg shadow-black/20 h-12 px-6 text-base font-semibold"
            >
              <Sparkles className="w-5 h-5 mr-2" />
              Proiect nou
            </Button>
          </div>
        </div>
      </div>

      {/* ── Main content ── */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-10 space-y-10 sm:space-y-12">

        {isLoading ? (
          <div className="flex items-center justify-center py-24">
            <Loader2 className="w-8 h-8 animate-spin text-cyan-500" />
          </div>
        ) : (
          <>
            {/* ── Templates quick-start (horizontal scroll) ── */}
            <section>
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <LayoutTemplate className="w-5 h-5 text-cyan-600" />
                  <h2 className="text-lg font-semibold text-slate-800">Începe rapid</h2>
                </div>
                <button
                  onClick={() => setNewOpen(true)}
                  className="text-sm font-medium text-cyan-600 hover:text-cyan-700 flex items-center gap-1 transition-colors"
                >
                  Vezi toate
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>

              <QuickTemplates onSelect={tpl => {
                setNewInitialTemplate(tpl);
                setNewOpen(true);
              }} />
            </section>

            {/* ── Own projects ── */}
            <section>
              <div className="flex items-center gap-2 mb-4 sm:mb-5">
                <FolderOpen className="w-5 h-5 text-slate-500" />
                <h2 className="text-lg font-semibold text-slate-800">Proiectele mele</h2>
                <Badge variant="secondary" className="text-xs">{ownProjects.length}</Badge>
              </div>

              {ownProjects.length === 0 ? (
                <EmptyState onCreate={() => setNewOpen(true)} />
              ) : (
                <AnimatePresence mode="popLayout">
                  <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gridAutoRows: '210px' }}>
                    {ownProjects.map(p => (
                      <ProjectCard
                        key={p.id}
                        project={p}
                        currentUser={currentUser}
                        onOpen={proj => navigate(`/CanvasEditor?id=${proj.id}`)}
                        onDelete={setDeleteProject}
                        onShare={setShareProject}
                        onClone={proj => cloneMutation.mutate(proj.id)}
                      />
                    ))}
                  </div>
                </AnimatePresence>
              )}
            </section>

            {/* ── Shared with me ── */}
            {sharedProjects.length > 0 && (
              <section>
                <div className="flex items-center gap-2 mb-4 sm:mb-5">
                  <Users className="w-5 h-5 text-slate-500" />
                  <h2 className="text-lg font-semibold text-slate-800">Distribuite cu mine</h2>
                  <Badge variant="secondary" className="text-xs">{sharedProjects.length}</Badge>
                </div>
                <AnimatePresence mode="popLayout">
                  <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gridAutoRows: '210px' }}>
                    {sharedProjects.map(p => (
                      <ProjectCard
                        key={p.id}
                        project={p}
                        currentUser={currentUser}
                        onOpen={proj => navigate(`/CanvasEditor?id=${proj.id}&mode=${proj.shared_permission}`)}
                        onDelete={() => {}}
                        onShare={() => {}}
                        onClone={proj => cloneMutation.mutate(proj.id)}
                      />
                    ))}
                  </div>
                </AnimatePresence>
              </section>
            )}
          </>
        )}
      </div>

      {/* ── Mobile floating action button ── */}
      <button
        onClick={() => setNewOpen(true)}
        className="sm:hidden fixed bottom-6 left-6 z-40 h-14 w-14 rounded-full bg-cyan-600 text-white shadow-xl shadow-cyan-300 flex items-center justify-center active:scale-95 transition-transform"
        aria-label="Proiect nou"
      >
        <Plus className="w-7 h-7" />
      </button>

      {/* ── Modals ── */}
      <NewProjectModal
        open={newOpen}
        onClose={() => { setNewOpen(false); setNewInitialTemplate(null); }}
        onCreate={(body) => createMutation.mutate(body)}
        loading={createMutation.isPending}
        initialTemplate={newInitialTemplate}
      />

      {shareProject && (
        <ShareDialog
          project={shareProject}
          open={!!shareProject}
          onClose={() => setShareProject(null)}
          onShare={handleShare}
          onRevoke={handleRevoke}
        />
      )}

      <Dialog open={!!deleteProject} onOpenChange={() => setDeleteProject(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Șterge proiect</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-slate-600">
            Ești sigur că vrei să ștergi <strong>„{deleteProject?.title}"</strong>?
            Această acțiune nu poate fi anulată.
          </p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteProject(null)}>Anulează</Button>
            <Button
              variant="destructive"
              onClick={() => deleteMutation.mutate(deleteProject.id)}
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Trash2 className="w-4 h-4 mr-2" />}
              Șterge
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// ------------------------------------------------------------------ QuickTemplates
function QuickTemplates({ onSelect }) {
  const scrollRef = useRef(null);
  const { data: templates = [], isLoading } = useQuery({
    queryKey: ['canvas-templates'],
    queryFn: canvasApi.templates,
    staleTime: 10 * 60_000,
  });

  // Pick first 8 templates for quick strip
  const quick = useMemo(() => templates.slice(0, 8), [templates]);

  return (
    <div className="relative">
      {/* Fade edges */}
      <div className="pointer-events-none absolute inset-y-0 left-0 w-8 bg-gradient-to-r from-slate-50 to-transparent z-10" />
      <div className="pointer-events-none absolute inset-y-0 right-0 w-8 bg-gradient-to-l from-slate-50 to-transparent z-10" />

      <div
        ref={scrollRef}
        className="flex gap-4 overflow-x-auto pb-4 pt-1 px-1 snap-x snap-mandatory scroll-smooth scrollbar-hide"
        style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
      >
        {isLoading ? (
          <div className="flex items-center justify-center py-8 w-full">
            <Loader2 className="w-6 h-6 animate-spin text-cyan-400" />
          </div>
        ) : (
          quick.map((tpl) => (
            <motion.button
              key={tpl.id}
              whileTap={{ scale: 0.97 }}
              onClick={() => onSelect(tpl)}
              className="group flex-shrink-0 w-36 sm:w-40 text-left rounded-xl overflow-hidden border border-slate-200 hover:border-cyan-400 hover:shadow-md transition-all duration-200 bg-white snap-start"
            >
              {/* Canvas preview (thumbnail or Fabric.js render) */}
              <div className="relative overflow-hidden" style={{ height: 100 }}>
                <TemplateCanvasPreview tpl={tpl} maxH={100} compact />
                <div className="absolute inset-0 bg-black/0 group-hover:bg-black/10 transition-colors pointer-events-none z-10" />
              </div>
              <div className="p-2.5">
                <p className="text-xs font-semibold text-slate-700 truncate">{tpl.title}</p>
                <p className="text-[10px] text-slate-400 mt-0.5">{tpl.width}×{tpl.height}</p>
              </div>
            </motion.button>
          ))
        )}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ EmptyState
function EmptyState({ onCreate }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="text-center py-16 sm:py-20 border-2 border-dashed border-slate-200 rounded-2xl bg-white"
    >
      <div className="mx-auto w-20 h-20 rounded-2xl bg-cyan-50 flex items-center justify-center mb-4">
        <Palette className="w-10 h-10 text-cyan-300" />
      </div>
      <p className="text-slate-600 font-semibold text-lg">Niciun proiect încă</p>
      <p className="text-slate-400 text-sm mt-1 max-w-xs mx-auto">
        Creează primul tău design folosind un template sau pornind de la zero.
      </p>
      <Button
        onClick={onCreate}
        className="mt-5 bg-cyan-600 hover:bg-cyan-700 text-white h-11 px-6"
      >
        <Plus className="w-5 h-5 mr-2" />
        Proiect nou
      </Button>
    </motion.div>
  );
}
